"""Read-only HTTP client for the Ansible Automation Platform API."""

import json
import logging
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional
from urllib.parse import urlparse


LOGGER = logging.getLogger(__name__)


class ApiClientError(RuntimeError):
    """Raised when an API request cannot be completed safely."""


class AapApiClient:
    """Perform authenticated, read-only requests against AAP APIs."""

    def __init__(
        self,
        base_url: str,
        token: str,
        verify_tls: bool = True,
        ca_cert: Optional[str] = None,
        timeout: int = 30,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("AAP API base URL must use HTTPS.")
        if not token:
            raise ValueError("An API token is required.")
        if timeout < 1:
            raise ValueError("Request timeout must be positive.")

        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.origin = self._origin(self.base_url)

        if not verify_tls:
            raise ValueError("TLS verification cannot be disabled.")

        if ca_cert:
            self.ssl_context = ssl.create_default_context(cafile=ca_cert)
        else:
            self.ssl_context = ssl.create_default_context()

    @staticmethod
    def _origin(url: str) -> str:
        parsed = urlparse(url)
        return "{}://{}".format(parsed.scheme, parsed.netloc)

    def _resolve_url(self, path: str) -> str:
        if path.startswith("https://"):
            url = path
        else:
            url = self.base_url + "/" + path.lstrip("/")

        if self._origin(url) != self.origin:
            raise ApiClientError("API pagination attempted to leave the configured origin.")

        return url

    def get(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Issue a GET request and decode its JSON response."""
        url = self._resolve_url(path)

        if params:
            query = urllib.parse.urlencode(params, doseq=True)
            separator = "&" if "?" in url else "?"
            url = "{}{}{}".format(url, separator, query)

        request = urllib.request.Request(
            url,
            headers={
                "Authorization": "Bearer {}".format(self.token),
                "Accept": "application/json",
                "User-Agent": "aap-operational-health/0.1.0",
            },
            method="GET",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=self.timeout,
                context=self.ssl_context,
            ) as response:
                body = response.read().decode("utf-8")
                if not body.strip():
                    return None
                return json.loads(body)
        except urllib.error.HTTPError as exc:
            raise ApiClientError(
                "AAP API returned HTTP {}".format(exc.code)
            ) from exc
        except urllib.error.URLError as exc:
            raise ApiClientError(
                "AAP API connection failed: {}".format(exc.reason)
            ) from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiClientError("AAP API returned an invalid JSON response.") from exc
        except TimeoutError as exc:
            raise ApiClientError("AAP API request timed out.") from exc

    def get_paginated(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        max_pages: int = 1000,
    ) -> Dict[str, Any]:
        """Retrieve a paginated API collection without leaving the API origin."""
        records = []
        page_count = 0
        next_path = path
        next_params = params
        reported_count = None

        while next_path:
            page_count += 1
            if page_count > max_pages:
                raise ApiClientError("Pagination exceeded configured maximum pages.")

            payload = self.get(next_path, next_params)
            next_params = None

            if not isinstance(payload, dict):
                raise ApiClientError("Expected an object from paginated API endpoint.")

            page_results = payload.get("results", [])
            if not isinstance(page_results, list):
                raise ApiClientError("API pagination results field is not a list.")

            records.extend(page_results)
            if isinstance(payload.get("count"), int):
                reported_count = payload["count"]

            next_value = payload.get("next")
            if next_value:
                next_path = self._resolve_url(str(next_value))
            else:
                next_path = None

        return {
            "results": records,
            "reported_count": reported_count,
            "collected_count": len(records),
            "pages": page_count,
            "complete": (
                reported_count is None or reported_count == len(records)
            ),
        }
