"""Read and parse selected Controller Prometheus metrics."""

import re
from typing import Any, Dict

from aap_health.api_client import ApiClientError, AapApiClient


METRICS_PATH = "/api/controller/v2/metrics/"

# Explicit allow-list: do not persist every metric label or arbitrary payload.
ALLOWED_METRICS = {
    "awx_status_total",
    "awx_instance_remaining_capacity",
    "callback_receiver_event_processing_avg_seconds",
}

METRIC_PATTERN = re.compile(
    r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+([-+]?(?:[0-9]*[.])?[0-9]+(?:[eE][-+]?[0-9]+)?)"
)


def parse_prometheus_metrics(text: str) -> Dict[str, Any]:
    """Parse allow-listed numeric metrics and retain their labels."""
    parsed: Dict[str, Any] = {}

    for line in text.splitlines():
        match = METRIC_PATTERN.match(line.strip())
        if not match:
            continue

        name, labels_text, value_text = match.groups()
        if name not in ALLOWED_METRICS:
            continue

        labels = {}
        if labels_text:
            for item in labels_text.split(","):
                if "=" not in item:
                    continue
                key, value = item.split("=", 1)
                labels[key.strip()] = value.strip().strip('"')

        parsed.setdefault(name, []).append({
            "labels": labels,
            "value": float(value_text),
        })

    return parsed


class MetricsCollector:
    """Collect optional Controller Prometheus metrics."""

    def __init__(self, client: AapApiClient) -> None:
        self.client = client

    def collect(self) -> Dict[str, Any]:
        """Retrieve metrics; permission errors remain collection limitations."""
        try:
            url = self.client._resolve_url(METRICS_PATH)
            request = __import__("urllib.request", fromlist=["Request"]).Request(
                url,
                headers={
                    "Authorization": "Bearer {}".format(self.client.token),
                    "Accept": "text/plain",
                    "User-Agent": "aap-operational-health/0.1.0",
                },
                method="GET",
            )
            with __import__("urllib.request", fromlist=["urlopen"]).urlopen(
                request,
                timeout=self.client.timeout,
                context=self.client.ssl_context,
            ) as response:
                body = response.read().decode("utf-8")

            return {
                "status": "COLLECTED",
                "metrics": parse_prometheus_metrics(body),
            }
        except Exception as exc:  # Collection is optional; report its failure.
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            return {
                "status": "UNAVAILABLE",
                "error": str(exc),
                "metrics": {},
            }
