"""Read-only HTTP client for the Ansible Automation Platform API."""

import json
import logging
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.parse import urlparse


LOGGER = logging.getLogger(__name__)


class ApiClientError(RuntimeError):
    """Raised when an API request cannot be completed safely."""


@dataclass(frozen=True)
class ApiClientConfig:
    """Connection settings for the AAP API client."""

    base_url: str
    token: str
    ca_cert: Optional[str] = None
    timeout: int = 30
    verify_tls: bool = True


class AapApiClient:
    """Perform authenticated, read-only requests against AAP APIs."""

    def __init__(self, config: ApiClientConfig) -> None:
        if not config.base_url.startswith("https://"):
            raise ValueError("AAP API base URL must use HTTPS.")
        if not config.token:
            raise ValueError("An API token is required.")
        if config.timeout < 1:
            raise ValueError("Request timeout must be positive.")

        self.config = config
        self.base_url = config.base_url.rstrip("/")
        self.origin = self._origin(self.base_url)

        if config.verify_tls:
            self.ssl_context = ssl.create_default_context(cafile=config.ca_cert or None)
        else:
            self.ssl_context = ssl._create_unverified_context()

    @staticmethod
    def _origin(url: str) -> str:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}"

    def build_url(self, path: str) -> str:
        """Resolve a relative or absolute URL within the configured API origin."""
        if path.startswith("https://"):
            url = path
        else:
            url = f"{self.base_url}/{path.lstrip('/')}"

        if self._origin(url) != self.origin:
            raise ApiClientError(
                "API pagination attempted to leave the configured origin."
            )

        return url

    def _request(self, path: str, accept: str) -> str:
        url = self.build_url(path)
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {self.config.token}",
                "Accept": accept,
                "User-Agent": "aap-operational-health/0.1.0",
            },
            method="GET",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=self.config.timeout,
                context=self.ssl_context,
            ) as response:
                return response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise ApiClientError(
                f"AAP API returned HTTP {exc.code}."
            ) from exc
        except urllib.error.URLError as exc:
            raise ApiClientError(
                f"AAP API connection failed: {exc.reason}"
            ) from exc
        except (UnicodeDecodeError, TimeoutError) as exc:
            raise ApiClientError("AAP API response could not be decoded or timed out.") from exc

    def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Issue a GET request and decode its JSON response."""
        url = self.build_url(path)

        if params:
            query = urllib.parse.urlencode(params, doseq=True)
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}{query}"

        body = self._request(url, "application/json")
        if not body.strip():
            return None

        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise ApiClientError("AAP API returned invalid JSON.") from exc

    def get_text(self, path: str, accept: str = "text/plain") -> str:
        """Issue a GET request and return its text response."""
        return self._request(path, accept)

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
                raise ApiClientError(
                    "Pagination exceeded configured maximum pages."
                )

            payload = self.get(next_path, next_params)
            next_params = None

            if not isinstance(payload, dict):
                raise ApiClientError(
                    "Expected an object from paginated API endpoint."
                )

            page_results = payload.get("results", [])
            if not isinstance(page_results, list):
                raise ApiClientError(
                    "API pagination results field is not a list."
                )

            records.extend(page_results)
            if isinstance(payload.get("count"), int):
                reported_count = payload["count"]

            next_value = payload.get("next")
            next_path = self.build_url(str(next_value)) if next_value else None

        return {
            "results": records,
            "reported_count": reported_count,
            "collected_count": len(records),
            "pages": page_count,
            "complete": (
                reported_count is None or reported_count == len(records)
            ),
        }
