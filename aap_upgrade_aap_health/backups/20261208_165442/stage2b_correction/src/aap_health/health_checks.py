"""Conservative health assessment based on collection and operational data."""

from typing import Any, Dict, List


def assess_health(
    document: Dict[str, Any],
    statistics: Dict[str, Any],
) -> Dict[str, Any]:
    """Assess known conditions without treating missing data as a failure."""
    findings: List[Dict[str, str]] = []
    controller = document.get("controller", {})

    ping = controller.get("ping", {})
    if ping.get("status") != "COLLECTED":
        findings.append({
            "severity": "UNKNOWN",
            "check": "controller_api",
            "message": "Controller API ping could not be collected.",
        })

    for name, result in controller.items():
        if name == "ping":
            continue
        if result.get("status") != "COLLECTED":
            findings.append({
                "severity": "UNKNOWN",
                "check": f"api_resource_{name}",
                "message": f"Resource collection unavailable: {name}",
            })
        elif not result.get("complete", False):
            findings.append({
                "severity": "WARNING",
                "check": f"api_resource_{name}",
                "message": f"Resource collection may be incomplete: {name}",
            })

    for key, label in (
        ("jobs", "job"),
        ("workflows", "workflow"),
    ):
        activity = statistics.get(key, {})
        failed = activity.get(
            "failed",
            activity.get("failed_count", 0),
        )
        if failed:
            findings.append({
                "severity": "WARNING",
                "check": f"{key}_failures",
                "message": (
                    f"{failed} failed {label} executions were collected."
                ),
            })

    if any(item["severity"] == "WARNING" for item in findings):
        overall = "REVIEW_REQUIRED"
    elif findings:
        overall = "DATA_INCOMPLETE"
    else:
        overall = "NO_FINDINGS"

    return {
        "overall_status": overall,
        "finding_count": len(findings),
        "findings": findings,
    }
