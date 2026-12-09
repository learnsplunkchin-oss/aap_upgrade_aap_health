"""Read and parse selected Controller Prometheus metrics."""

import re
from typing import Any, Dict

from aap_health.api_client import ApiClientError, AapApiClient


METRICS_PATH = "/api/controller/v2/metrics/"

ALLOWED_METRICS = {
    "awx_status_total",
    "awx_instance_remaining_capacity",
    "callback_receiver_event_processing_avg_seconds",
}

METRIC_PATTERN = re.compile(
    r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+"
    r"([-+]?(?:[0-9]*[.])?[0-9]+(?:[eE][-+]?[0-9]+)?)"
)


class MetricsCollector:
    """Collect optional Controller Prometheus metrics."""

    def __init__(self, client: AapApiClient) -> None:
        self.client = client

    @staticmethod
    def parse(text: str) -> Dict[str, Any]:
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

    def collect(self) -> Dict[str, Any]:
        """Retrieve metrics; API permission errors remain collection limitations."""
        try:
            body = self.client.get_text(METRICS_PATH)
            return {
                "status": "COLLECTED",
                "metrics": self.parse(body),
            }
        except ApiClientError as exc:
            return {
                "status": "UNAVAILABLE",
                "error": str(exc),
                "metrics": {},
            }
