"""Command-line entry point for AAP operational health collection."""

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from aap_health.api_client import AapApiClient, ApiClientConfig
from aap_health.collectors.controller import ControllerCollector
from aap_health.collectors.metrics import MetricsCollector
from aap_health.health_checks import assess_health
from aap_health.normalizer import normalize_collection
from aap_health.recommendations import generate_recommendations
from aap_health.reporting import write_daily_report, write_json
from aap_health.statistics import calculate_statistics


LOGGER = logging.getLogger("aap_health")


def _arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Read-only AAP operational health collector."
    )
    parser.add_argument(
        "command",
        choices=("collect", "daily-check"),
        help="Collection mode.",
    )
    parser.add_argument("--base-url", default=os.environ.get("AAP_BASE_URL"))
    parser.add_argument("--token-env", default="AAP_API_TOKEN")
    parser.add_argument("--ca-cert", default=os.environ.get("AAP_CA_CERT"))
    parser.add_argument("--verify-tls", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--activity-days", type=int, default=30)
    parser.add_argument("--page-size", type=int, default=200)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--output-dir", default="reports")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args()


def _save_raw(data_dir: str, raw: Dict[str, Any]) -> str:
    """Write a timestamped raw collection file."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = str(Path(data_dir) / "raw" / f"collection_{timestamp}.json")
    write_json(path, raw)
    return path


def run() -> int:
    """Run collection and report generation."""
    args = _arguments()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if not args.base_url:
        LOGGER.error("AAP_BASE_URL or --base-url is required.")
        return 2

    token = os.environ.get(args.token_env)
    if not token:
        LOGGER.error(
            "API token environment variable %s is not set.",
            args.token_env,
        )
        return 2

    try:
        client = AapApiClient(ApiClientConfig(
            base_url=args.base_url,
            token=token,
            ca_cert=args.ca_cert,
            timeout=args.timeout,
            verify_tls=args.verify_tls,
        ))
        controller = ControllerCollector(
            client,
            activity_days=args.activity_days,
            page_size=args.page_size,
        ).collect()
        metrics = MetricsCollector(client).collect()

        raw = {
            "collection_time": datetime.now(timezone.utc).isoformat(),
            "controller": controller,
            "metrics": metrics,
        }

        raw_path = _save_raw(args.data_dir, raw)
        normalized = normalize_collection(raw, args.base_url)
        normalized_path = str(
            Path(args.data_dir) / "normalized" / "latest.json"
        )
        write_json(normalized_path, normalized)

        statistics = calculate_statistics(normalized)
        health = assess_health(normalized, statistics)
        recommendations = generate_recommendations(
            normalized,
            statistics,
        )

        report_path = write_daily_report(
            args.output_dir,
            normalized,
            statistics,
            health,
            recommendations,
        )

        LOGGER.info("Raw collection: %s", raw_path)
        LOGGER.info("Normalized data: %s", normalized_path)
        LOGGER.info("Daily report: %s", report_path)
        LOGGER.info("Health status: %s", health["overall_status"])
        LOGGER.info(
            "Operational recommendations: %d",
            len(recommendations),
        )
        return 0
    except (ValueError, OSError) as exc:
        LOGGER.error("Collection failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(run())
