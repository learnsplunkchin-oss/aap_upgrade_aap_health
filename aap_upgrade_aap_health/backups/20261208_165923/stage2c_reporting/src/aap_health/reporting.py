"""Persist normalized collection and health report documents."""

import json
import os
from pathlib import Path
from typing import Any, Dict


def write_json(path: str, document: Dict[str, Any]) -> None:
    """Atomically write a JSON document with restrictive file permissions."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")

    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2, sort_keys=True)
        handle.write("\n")

    os.chmod(str(temporary), 0o640)
    temporary.replace(destination)


def write_daily_report(
    output_dir: str,
    normalized: Dict[str, Any],
    statistics: Dict[str, Any],
    health: Dict[str, Any],
) -> str:
    """Write a dated daily report and update the latest summary."""
    collection_date = normalized["collection_time"][:10]
    report = {
        "schema_version": "1.0",
        "collection_time": normalized["collection_time"],
        "platform": normalized["platform"],
        "health": health,
        "statistics": statistics,
        "collection": {
            "controller": {
                name: {
                    "status": result.get("status"),
                    "reported_count": result.get("reported_count"),
                    "collected_count": result.get("collected_count"),
                    "complete": result.get("complete"),
                    "error": result.get("error"),
                }
                for name, result in normalized.get("controller", {}).items()
            },
            "metrics_status": normalized.get("metrics", {}).get("status"),
        },
    }

    daily_path = os.path.join(output_dir, "daily", collection_date + ".json")
    latest_path = os.path.join(output_dir, "latest", "health_summary.json")
    write_json(daily_path, report)
    write_json(latest_path, report)
    return daily_path
