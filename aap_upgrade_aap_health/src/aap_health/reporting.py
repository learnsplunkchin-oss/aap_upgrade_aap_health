"""Persist normalized collection and health report documents."""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional


def write_json(path: str, document: Dict[str, Any]) -> None:
    """Atomically write a JSON document with restrictive file permissions."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")

    try:
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, sort_keys=True)
            handle.write("\n")

        os.chmod(str(temporary), 0o640)
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()


def _collection_summary(normalized: Dict[str, Any]) -> Dict[str, Any]:
    """Return collection metadata without copying collected resource records."""
    controller = {
        name: {
            "status": result.get("status"),
            "reported_count": result.get("reported_count"),
            "collected_count": result.get("collected_count"),
            "complete": result.get("complete"),
            "error": result.get("error"),
        }
        for name, result in normalized.get("controller", {}).items()
    }

    return {
        "controller": controller,
        "metrics_status": normalized.get("metrics", {}).get("status"),
    }


def write_daily_report(
    output_dir: str,
    normalized: Dict[str, Any],
    statistics: Dict[str, Any],
    health: Dict[str, Any],
    recommendations: Optional[List[Dict[str, str]]] = None,
) -> str:
    """Write a dated daily report and update the latest health summary."""
    collection_time = normalized["collection_time"]
    collection_date = collection_time[:10]

    report = {
        "schema_version": "1.0",
        "collection_time": collection_time,
        "platform": normalized["platform"],
        "health": health,
        "recommendations": recommendations or [],
        "statistics": statistics,
        "collection": _collection_summary(normalized),
    }

    daily_path = os.path.join(output_dir, "daily", collection_date + ".json")
    latest_path = os.path.join(output_dir, "latest", "health_summary.json")

    write_json(daily_path, report)
    write_json(latest_path, report)

    return daily_path
