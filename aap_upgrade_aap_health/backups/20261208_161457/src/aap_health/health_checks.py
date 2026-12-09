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
                "check": "api_resource_{}".format(name),
                "message": "Resource collection unavailable: {}".format(name),
            })
        elif not result.get("complete", False):
            findings.append({
                "severity": "WARNING",
                "check": "api_resource_{}".format(name),
                "message": "Resource collection may be incomplete: {}".format(name),
            })

    job_stats = statistics.get("jobs", {})
    if job_stats.get("failed_count", 0) > 0:
        findings.append({
            "severity": "WARNING",
            "check": "job_failures",
            "message": "{} failed job executions were collected.".format(
                job_stats["failed_count"]
            ),
        })

    workflow_stats = statistics.get("workflows", {})
    if workflow_stats.get("failed_count", 0) > 0:
        findings.append({
            "severity": "WARNING",
            "check": "workflow_failures",
            "message": "{} failed workflow executions were collected.".format(
                workflow_stats["failed_count"]
            ),
        })

    if not findings:
        overall = "NO_FINDINGS"
    elif any(item["severity"] == "WARNING" for item in findings):
        overall = "REVIEW_REQUIRED"
    else:
        overall = "DATA_INCOMPLETE"

    return {
        "overall_status": overall,
        "finding_count": len(findings),
        "findings": findings,
    }
