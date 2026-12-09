"""Conservative health assessment based on collection and operational data."""

from typing import Any, Dict, List


def _activity_status(
    document: Dict[str, Any],
    statistics: Dict[str, Any],
) -> Dict[str, str]:
    """Describe coverage of the collected job activity window."""
    controller = document.get("controller", {})
    names = ("jobs", "workflow_jobs")
    resources = [controller.get(name) for name in names]

    if any(not isinstance(item, dict) for item in resources):
        return {
            "status": "UNKNOWN",
            "message": (
                "Job activity coverage cannot be determined because "
                "one or more activity collections are missing."
            ),
        }

    total = sum(
        statistics.get(key, {}).get("total", 0)
        for key in ("jobs", "workflows")
    )

    complete = all(
        item.get("status") == "COLLECTED"
        and item.get("complete") is True
        for item in resources
    )

    if not complete and total:
        return {
            "status": "PARTIAL_DATA",
            "message": (
                "Some job activity was collected, but one or more "
                "activity collections are unavailable or incomplete."
            ),
        }

    if not complete:
        return {
            "status": "DATA_INCOMPLETE",
            "message": (
                "No job activity was returned, and one or more activity "
                "collections are unavailable or incomplete. Zero activity "
                "cannot be confirmed."
            ),
        }

    if total:
        return {
            "status": "ACTIVITY_PRESENT",
            "message": (
                f"{total} job and workflow executions were collected "
                "within the configured activity window."
            ),
        }

    return {
        "status": "NO_ACTIVITY",
        "message": (
            "No job or workflow executions were returned within the "
            "configured activity window. This does not establish that "
            "the AAP environment is healthy or has never run jobs."
        ),
    }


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
        elif result.get("complete") is False:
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

    activity = _activity_status(document, statistics)

    return {
        "overall_status": overall,
        "finding_count": len(findings),
        "findings": findings,
        "activity_status": activity["status"],
        "activity_message": activity["message"],
    }
