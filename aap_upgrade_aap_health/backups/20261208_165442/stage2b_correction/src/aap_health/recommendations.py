"""Evidence-based operational recommendations for AAP administrators."""

from typing import Any, Dict, List


def generate_recommendations(
    document: Dict[str, Any],
    statistics: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Generate follow-up actions from directly observed conditions."""
    recommendations: List[Dict[str, str]] = []
    controller = document.get("controller", {})

    for name, result in controller.items():
        if name == "ping":
            continue
        if result.get("status") != "COLLECTED":
            recommendations.append({
                "severity": "INFO",
                "category": "collection",
                "evidence": f"{name} collection was unavailable.",
                "action": (
                    "Review API permissions, endpoint availability, "
                    "and collection logs."
                ),
            })
        elif not result.get("complete", False):
            recommendations.append({
                "severity": "REVIEW",
                "category": "collection",
                "evidence": f"{name} collection was incomplete.",
                "action": (
                    "Review pagination and API collection limits before "
                    "relying on this resource's totals."
                ),
            })

    for key, label in (("jobs", "job"), ("workflows", "workflow")):
        activity = statistics.get(key, {})
        failed = activity.get("failed", activity.get("failed_count", 0))
        if failed:
            recommendations.append({
                "severity": "REVIEW",
                "category": "execution",
                "evidence": f"{failed} failed {label} executions were collected.",
                "action": (
                    f"Review failed {label} executions and identify recurring "
                    "templates or common failure causes."
                ),
            })

        pending = activity.get("status_counts", {}).get("pending", 0)
        if pending:
            recommendations.append({
                "severity": "REVIEW",
                "category": "queue",
                "evidence": f"{pending} pending {label} executions were collected.",
                "action": (
                    "Review the pending execution queue and confirm that "
                    "execution capacity and scheduling are appropriate."
                ),
            })

    instances = controller.get("instances", {})
    if instances.get("status") == "COLLECTED":
        for instance in instances.get("results", []):
            capacity = instance.get("capacity")
            consumed = instance.get("consumed_capacity")
            if (
                isinstance(capacity, (int, float))
                and isinstance(consumed, (int, float))
                and capacity > 0
                and consumed >= capacity
            ):
                hostname = str(instance.get("hostname", instance.get("id")))
                recommendations.append({
                    "severity": "REVIEW",
                    "category": "capacity",
                    "evidence": (
                        f"Instance {hostname} reports consumed capacity "
                        f"{consumed} against capacity {capacity}."
                    ),
                    "action": (
                        "Review instance workload distribution and available "
                        "execution capacity."
                    ),
                })

    return recommendations
