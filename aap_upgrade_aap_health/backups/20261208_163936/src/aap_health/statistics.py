"""Operational statistics derived from normalized Controller records."""

from collections import Counter
from typing import Any, Dict, List


def _records(document: Dict[str, Any], name: str) -> List[Dict[str, Any]]:
    resource = document.get("controller", {}).get(name, {})
    if resource.get("status") != "COLLECTED":
        return []
    return resource.get("results", [])


def _count_status(records: List[Dict[str, Any]]) -> Dict[str, int]:
    counts = Counter(
        str(record.get("status", "unknown")).lower()
        for record in records
    )
    return dict(counts)


def _top_successful(records: List[Dict[str, Any]], key: str) -> List[Dict[str, Any]]:
    counts = Counter()

    for record in records:
        if str(record.get("status", "")).lower() != "successful":
            continue
        value = record.get(key)
        if isinstance(value, dict):
            value = value.get("id")
        if value is not None:
            counts[str(value)] += 1

    return [
        {"id": item, "successful_executions": count}
        for item, count in counts.most_common(5)
    ]


def calculate_statistics(document: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate point-in-time resources and activity-window statistics."""
    hosts = _records(document, "hosts")
    users = _records(document, "users")
    jobs = _records(document, "jobs")
    workflows = _records(document, "workflow_jobs")
    project_updates = _records(document, "project_updates")

    completed_jobs = [
        item for item in jobs
        if str(item.get("status", "")).lower() in ("successful", "failed")
    ]
    successful_jobs = [
        item for item in completed_jobs
        if str(item.get("status", "")).lower() == "successful"
    ]

    completed_workflows = [
        item for item in workflows
        if str(item.get("status", "")).lower() in ("successful", "failed")
    ]
    successful_workflows = [
        item for item in completed_workflows
        if str(item.get("status", "")).lower() == "successful"
    ]

    job_templates = _top_successful(jobs, "job_template")
    workflow_templates = _top_successful(workflows, "workflow_job_template")
    project_counts = _top_successful(jobs, "project")

    return {
        "resources": {
            "hosts": {
                "total_collected": len(hosts),
                "enabled": sum(1 for item in hosts if item.get("enabled") is True),
                "disabled": sum(1 for item in hosts if item.get("enabled") is False),
            },
            "users": {
                "total_collected": len(users),
                "active": sum(1 for item in users if item.get("is_active") is True),
                "inactive": sum(1 for item in users if item.get("is_active") is False),
            },
        },
        "jobs": {
            "status_counts": _count_status(jobs),
            "completed_count": len(completed_jobs),
            "successful_count": len(successful_jobs),
            "failed_count": len(completed_jobs) - len(successful_jobs),
            "success_rate_percent": (
                round(len(successful_jobs) * 100 / len(completed_jobs), 2)
                if completed_jobs else None
            ),
            "top_successful_templates": job_templates,
            "top_successful_projects": project_counts,
        },
        "workflows": {
            "status_counts": _count_status(workflows),
            "completed_count": len(completed_workflows),
            "successful_count": len(successful_workflows),
            "failed_count": len(completed_workflows) - len(successful_workflows),
            "success_rate_percent": (
                round(
                    len(successful_workflows) * 100 / len(completed_workflows),
                    2,
                )
                if completed_workflows else None
            ),
            "top_successful_templates": workflow_templates,
        },
        "project_updates": {
            "status_counts": _count_status(project_updates),
        },
    }
