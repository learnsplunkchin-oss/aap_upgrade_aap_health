"""Dashboard statistics derived from normalized Controller records."""

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional


def _resource(document: Dict[str, Any], name: str) -> Dict[str, Any]:
    """Return one Controller resource result."""
    return document.get("controller", {}).get(name, {})


def _records(document: Dict[str, Any], name: str) -> List[Dict[str, Any]]:
    """Return collected records only when the resource was available."""
    resource = _resource(document, name)
    if resource.get("status") != "COLLECTED":
        return []
    return resource.get("results", [])


def _total(document: Dict[str, Any], name: str) -> Dict[str, Any]:
    """Return reported and collected totals with completeness metadata."""
    resource = _resource(document, name)
    records = resource.get("results", [])
    collected = resource.get("collected_count", len(records))
    reported = resource.get("reported_count")

    return {
        "total": reported if isinstance(reported, int) else collected,
        "collected": collected,
        "complete": resource.get("complete", False),
        "status": resource.get("status", "UNKNOWN"),
    }


def _count_status(records: List[Dict[str, Any]]) -> Dict[str, int]:
    """Count records by normalized status."""
    counts = Counter(
        str(record.get("status", "unknown")).lower()
        for record in records
    )
    return dict(sorted(counts.items()))


def _relation(record: Dict[str, Any], field: str) -> Dict[str, Any]:
    """Resolve a relationship from summary fields or the resource field."""
    summary = record.get("summary_fields", {})
    if isinstance(summary, dict):
        related = summary.get(field)
        if isinstance(related, dict):
            return related

    value = record.get(field)
    if isinstance(value, dict):
        return value
    if value is not None:
        return {"id": value}
    return {}


def _relation_label(record: Dict[str, Any], field: str) -> Optional[str]:
    """Return a related resource name, falling back to its ID."""
    related = _relation(record, field)
    name = related.get("name") or related.get("username")
    if name:
        return str(name)

    identifier = related.get("id")
    return str(identifier) if identifier is not None else None


def _top(
    records: List[Dict[str, Any]],
    relation: str,
    status_filter: str,
) -> List[Dict[str, Any]]:
    """Return the five most frequent related resources for a status."""
    counts = Counter()

    for record in records:
        if str(record.get("status", "")).lower() != status_filter:
            continue

        label = _relation_label(record, relation)
        if label:
            counts[label] += 1

    return [
        {"name": name, "executions": count}
        for name, count in counts.most_common(5)
    ]


def _daily_trend(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group execution counts by the UTC date in the started field."""
    days = defaultdict(Counter)

    for record in records:
        started = record.get("started")
        if not started:
            continue

        try:
            day = datetime.fromisoformat(
                str(started).replace("Z", "+00:00")
            ).date().isoformat()
        except ValueError:
            continue

        status = str(record.get("status", "unknown")).lower()
        days[day][status] += 1

    return [
        {
            "date": day,
            "total": sum(counts.values()),
            "successful": counts.get("successful", 0),
            "failed": counts.get("failed", 0),
            "running": counts.get("running", 0),
            "other": sum(
                count for status, count in counts.items()
                if status not in ("successful", "failed", "running")
            ),
        }
        for day, counts in sorted(days.items())
    ]


def _duration_summary(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize numeric execution durations in seconds."""
    durations = [
        float(record["elapsed"])
        for record in records
        if isinstance(record.get("elapsed"), (int, float))
        and float(record["elapsed"]) >= 0
    ]

    if not durations:
        return {
            "count": 0,
            "average_seconds": None,
            "maximum_seconds": None,
        }

    return {
        "count": len(durations),
        "average_seconds": round(sum(durations) / len(durations), 2),
        "maximum_seconds": round(max(durations), 2),
    }


def _resource_summary(
    document: Dict[str, Any],
    name: str,
) -> Dict[str, Any]:
    """Summarize an inventory resource and enabled state when available."""
    records = _records(document, name)
    result = _total(document, name)
    result["enabled"] = sum(
        1 for item in records if item.get("enabled") is True
    )
    result["disabled"] = sum(
        1 for item in records if item.get("enabled") is False
    )
    return result


def _user_summary(document: Dict[str, Any]) -> Dict[str, Any]:
    """Summarize users using the API is_active field."""
    records = _records(document, "users")
    result = _total(document, "users")
    result["active"] = sum(
        1 for item in records if item.get("is_active") is True
    )
    result["inactive"] = sum(
        1 for item in records if item.get("is_active") is False
    )
    return result


def _activity_summary(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Calculate status counts and completed-only success rates."""
    completed = [
        item for item in records
        if str(item.get("status", "")).lower() in ("successful", "failed")
    ]
    successful = [
        item for item in completed
        if str(item.get("status", "")).lower() == "successful"
    ]
    failed = len(completed) - len(successful)

    return {
        "status_counts": _count_status(records),
        "total": len(records),
        "completed": len(completed),
        "completed_count": len(completed),
        "successful": len(successful),
        "failed": failed,
        "running": sum(
            1 for item in records
            if str(item.get("status", "")).lower() == "running"
        ),
        "success_rate_percent": (
            round(len(successful) * 100 / len(completed), 2)
            if completed else None
        ),
        "daily_trend": _daily_trend(records),
        "duration": _duration_summary(records),
    }


def calculate_statistics(document: Dict[str, Any]) -> Dict[str, Any]:
    """Calculate dashboard resource, job, workflow and project statistics."""
    jobs = _records(document, "jobs")
    workflows = _records(document, "workflow_jobs")
    updates = _records(document, "project_updates")

    project_counts = Counter()
    for job in jobs:
        if str(job.get("status", "")).lower() != "successful":
            continue
        project_name = _relation_label(job, "project")
        if project_name:
            project_counts[project_name] += 1

    return {
        "resources": {
            "hosts": _resource_summary(document, "hosts"),
            "users": _user_summary(document),
            "inventories": _total(document, "inventories"),
            "teams": _total(document, "teams"),
            "organizations": _total(document, "organizations"),
            "projects": _total(document, "projects"),
            "job_templates": _total(document, "job_templates"),
            "workflow_job_templates": _total(
                document, "workflow_job_templates"
            ),
            "jobs": _total(document, "jobs"),
            "workflow_jobs": _total(document, "workflow_jobs"),
            "project_updates": _total(document, "project_updates"),
            "instances": _total(document, "instances"),
            "instance_groups": _total(document, "instance_groups"),
        },
        "jobs": {
            **_activity_summary(jobs),
            "top_successful_templates": _top(
                jobs, "job_template", "successful"
            ),
            "top_failed_templates": _top(jobs, "job_template", "failed"),
            "top_successful_projects": [
                {"name": name, "successful_executions": count}
                for name, count in project_counts.most_common(5)
            ],
        },
        "workflows": {
            **_activity_summary(workflows),
            "top_successful_templates": _top(
                workflows, "workflow_job_template", "successful"
            ),
            "top_failed_templates": _top(
                workflows, "workflow_job_template", "failed"
            ),
        },
        "project_updates": {
            "status_counts": _count_status(updates),
            "total": len(updates),
            "successful": sum(
                1 for item in updates
                if str(item.get("status", "")).lower() == "successful"
            ),
            "failed": sum(
                1 for item in updates
                if str(item.get("status", "")).lower() == "failed"
            ),
            "daily_trend": _daily_trend(updates),
        },
    }
