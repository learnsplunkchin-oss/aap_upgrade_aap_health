"""Controller API resource collection."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from aap_health.api_client import ApiClientError, AapApiClient


CONTROLLER_PREFIX = "/api/controller/v2/"

RESOURCE_ENDPOINTS = {
    "hosts": "hosts/",
    "inventories": "inventories/",
    "teams": "teams/",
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

# Only retain fields needed for operational reporting.
# The API may return additional fields; they are deliberately discarded.
SAFE_FIELDS = {
    "hosts": (
        "id", "name", "enabled", "inventory", "last_job", "last_job_host",
    ),
    "inventories": ("id", "name", "kind", "organization", "total_hosts"),
    "teams": ("id", "name", "organization"),
    "users": ("id", "username", "is_active", "is_superuser", "is_system_auditor"),
    "projects": (
        "id", "name", "scm_type", "status", "last_job_run", "last_job_failed",
        "last_update", "last_update_failed", "organization",
    ),
    "job_templates": (
        "id", "name", "description", "job_type", "project", "inventory",
        "organization", "last_job_run", "last_job_failed",
    ),
    "workflow_job_templates": (
        "id", "name", "description", "organization", "last_job_run",
        "last_job_failed",
    ),
    "jobs": (
        "id", "name", "status", "failed", "started", "finished", "elapsed",
        "job_template", "project", "launch_type", "execution_node",
        "controller_node", "workflow_job",
    ),
    "workflow_jobs": (
        "id", "name", "status", "failed", "started", "finished", "elapsed",
        "workflow_job_template", "launch_type",
    ),
    "project_updates": (
        "id", "name", "status", "failed", "started", "finished", "elapsed",
        "project",
    ),
    "instances": (
        "id", "hostname", "enabled", "node_type", "capacity",
        "consumed_capacity", "remaining_capacity", "health_check_pending",
    ),
    "instance_groups": (
        "id", "name", "is_container_group", "capacity", "consumed_capacity",
    ),
}


def _safe_records(resource: str, records: list) -> list:
    allowed = SAFE_FIELDS.get(resource, ())
    output = []

    for record in records:
        if not isinstance(record, dict):
            continue
        output.append({
            field: record[field]
            for field in allowed
            if field in record
        })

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

    def _collect_resource(
        self,
        resource: str,
        endpoint: str,
        activity: bool = False,
    ) -> Dict[str, Any]:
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
        """Collect resource and activity datasets."""
        output: Dict[str, Any] = {}

        try:
            output["ping"] = {
                "status": "COLLECTED",
                "data": self.client.get(CONTROLLER_PREFIX + "ping/"),
            }
        except ApiClientError as exc:
            output["ping"] = {"status": "UNAVAILABLE", "error": str(exc)}

        for resource, endpoint in RESOURCE_ENDPOINTS.items():
            is_activity = resource in (
                "jobs", "workflow_jobs", "project_updates"
            )
            output[resource] = self._collect_resource(
                resource,
                endpoint,
                activity=is_activity,
            )

        return output
