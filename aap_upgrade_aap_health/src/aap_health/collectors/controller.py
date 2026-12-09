"""Read-only collection of dashboard resources from the AAP Controller API."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from aap_health.api_client import ApiClientError, AapApiClient


CONTROLLER_PREFIX = "/api/controller/v2/"

RESOURCE_ENDPOINTS = {
    "hosts": "hosts/",
    "inventories": "inventories/",
    "teams": "teams/",
    "organizations": "organizations/",
    "users": "users/",
    "projects": "projects/",
    "job_templates": "job_templates/",
    "workflow_job_templates": "workflow_job_templates/",
    "jobs": "jobs/",
    "workflow_jobs": "workflow_jobs/",
    "project_updates": "project_updates/",
    "instances": "instances/",
    "instance_groups": "instance_groups/",
}

SAFE_FIELDS = {
    "hosts": ("id", "name", "enabled", "inventory", "summary_fields"),
    "inventories": (
        "id", "name", "kind", "organization", "total_hosts", "summary_fields",
    ),
    "teams": ("id", "name", "organization", "summary_fields"),
    "organizations": ("id", "name", "description", "summary_fields"),
    "users": (
        "id", "username", "is_active", "is_superuser",
        "is_system_auditor", "summary_fields",
    ),
    "projects": (
        "id", "name", "scm_type", "status", "last_job_run",
        "last_job_failed", "last_update", "last_update_failed",
        "organization", "summary_fields",
    ),
    "job_templates": (
        "id", "name", "description", "job_type", "project",
        "inventory", "organization", "last_job_run",
        "last_job_failed", "summary_fields",
    ),
    "workflow_job_templates": (
        "id", "name", "description", "organization",
        "last_job_run", "last_job_failed", "summary_fields",
    ),
    "jobs": (
        "id", "name", "status", "failed", "started", "finished",
        "elapsed", "job_template", "project", "launch_type",
        "execution_node", "controller_node", "workflow_job",
        "summary_fields",
    ),
    "workflow_jobs": (
        "id", "name", "status", "failed", "started", "finished",
        "elapsed", "workflow_job_template", "launch_type",
        "summary_fields",
    ),
    "project_updates": (
        "id", "name", "status", "failed", "started", "finished",
        "elapsed", "project", "summary_fields",
    ),
    "instances": (
        "id", "hostname", "enabled", "node_type", "capacity",
        "consumed_capacity", "percent_capacity_remaining",
        "health_check_pending", "summary_fields",
    ),
    "instance_groups": (
        "id", "name", "is_container_group", "capacity",
        "consumed_capacity", "percent_capacity_remaining",
        "jobs_running", "jobs_total", "summary_fields",
    ),
}

SAFE_RELATIONS = {
    "project",
    "job_template",
    "workflow_job_template",
    "organization",
    "inventory",
}


def _safe_summary_fields(value: Any) -> Dict[str, Any]:
    """Keep only selected relationship names and IDs."""
    if not isinstance(value, dict):
        return {}

    output = {}
    for relation in SAFE_RELATIONS:
        item = value.get(relation)
        if not isinstance(item, dict):
            continue

        safe_item = {
            field: item[field]
            for field in ("id", "name", "username")
            if field in item and isinstance(item[field], (str, int))
        }
        if safe_item:
            output[relation] = safe_item

    return output


def _safe_records(resource: str, records: list) -> list:
    """Filter API records to explicitly approved fields."""
    allowed = SAFE_FIELDS.get(resource, ())
    output = []

    for record in records:
        if not isinstance(record, dict):
            continue

        item = {
            field: record[field]
            for field in allowed
            if field in record and field != "summary_fields"
        }
        item["summary_fields"] = _safe_summary_fields(
            record.get("summary_fields")
        )
        output.append(item)

    return output


class ControllerCollector:
    """Collect selected Controller resources through Platform Gateway."""

    def __init__(
        self,
        client: AapApiClient,
        activity_days: int = 30,
        page_size: int = 200,
    ) -> None:
        if activity_days < 1:
            raise ValueError("Activity window must be at least one day.")
        if page_size < 1:
            raise ValueError("Page size must be positive.")

        self.client = client
        self.activity_days = activity_days
        self.page_size = page_size

    def _activity_filter(self) -> Dict[str, Any]:
        start = datetime.now(timezone.utc) - timedelta(days=self.activity_days)
        return {
            "started__gte": start.isoformat(timespec="seconds"),
            "order_by": "-started",
            "page_size": self.page_size,
        }

    def collect_resource(
        self,
        resource: str,
        activity: bool = False,
    ) -> Dict[str, Any]:
        """Collect one configured Controller resource."""
        endpoint = RESOURCE_ENDPOINTS.get(resource)
        if endpoint is None:
            raise ValueError(f"Unsupported Controller resource: {resource}")

        params: Optional[Dict[str, Any]] = {"page_size": self.page_size}
        if activity:
            params = self._activity_filter()

        try:
            result = self.client.get_paginated(
                CONTROLLER_PREFIX + endpoint,
                params=params,
            )
            result["status"] = "COLLECTED"
            result["results"] = _safe_records(resource, result["results"])
            return result
        except ApiClientError as exc:
            return {
                "status": "UNAVAILABLE",
                "error": str(exc),
                "results": [],
                "reported_count": None,
                "collected_count": 0,
                "pages": 0,
                "complete": False,
            }

    def collect(self) -> Dict[str, Any]:
        """Collect point-in-time resources and activity-window resources."""
        output = {}

        try:
            output["ping"] = {
                "status": "COLLECTED",
                "data": self.client.get(CONTROLLER_PREFIX + "ping/"),
            }
        except ApiClientError as exc:
            output["ping"] = {"status": "UNAVAILABLE", "error": str(exc)}

        activity_resources = {"jobs", "workflow_jobs", "project_updates"}
        for resource in RESOURCE_ENDPOINTS:
            output[resource] = self.collect_resource(
                resource,
                activity=resource in activity_resources,
            )

        return output
