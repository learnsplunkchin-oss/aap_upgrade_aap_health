"""Normalize raw API collection results into a stable report structure."""

from datetime import datetime, timezone
from typing import Any, Dict


def normalize_collection(raw: Dict[str, Any], aap_base_url: str) -> Dict[str, Any]:
    """Build a versioned normalized document."""
    resources = raw.get("controller", {})
    normalized_resources = {}

    for name, result in resources.items():
        if name in ("ping",):
            normalized_resources[name] = result
            continue

        normalized_resources[name] = {
            "status": result.get("status", "UNKNOWN"),
            "reported_count": result.get("reported_count"),
            "collected_count": result.get("collected_count", 0),
            "complete": result.get("complete", False),
            "pages": result.get("pages", 0),
            "results": result.get("results", []),
        }
        if result.get("error"):
            normalized_resources[name]["error"] = result["error"]

    return {
        "schema_version": "1.0",
        "collection_time": datetime.now(timezone.utc).isoformat(),
        "platform": {
            "product": "Ansible Automation Platform",
            "base_url": aap_base_url,
        },
        "controller": normalized_resources,
        "metrics": raw.get("metrics", {}),
    }
