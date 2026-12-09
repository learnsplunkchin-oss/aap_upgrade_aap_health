"""Evidence-based operational recommendations for AAP administrators."""

from typing import Any, Dict, List


def _recommendation(
    severity: str,
    category: str,
    evidence: str,
    action: str,
) -> Dict[str, str]:
    """Build a consistently structured recommendation."""
    return {
        "severity": severity,
        "category": category,
        "evidence": evidence,
        "action": action,
    }


def _collection_recommendations(
    controller: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Report unavailable and explicitly incomplete API collections."""
    recommendations: List[Dict[str, str]] = []

    for name, result in controller.items():
        if name == "ping":
            continue

        if result.get("status") != "COLLECTED":
            recommendations.append(_recommendation(
                "INFO",
                "collection",
                f"{name} collection was unavailable.",
                (
                    "Review API permissions, endpoint availability, "
                    "and collection logs."
                ),
            ))
        elif result.get("complete") is False:
            recommendations.append(_recommendation(
                "REVIEW",
                "collection",
                f"{name} collection was incomplete.",
                (
                    "Review pagination and API collection limits before "
                    "relying on this resource's totals."
                ),
            ))

    return recommendations


def _execution_recommendations(
    statistics: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Report failed and pending job and workflow executions."""
    recommendations: List[Dict[str, str]] = []

    for key, label in (("jobs", "job"), ("workflows", "workflow")):
        activity = statistics.get(key, {})
        failed = activity.get("failed", activity.get("failed_count", 0))

        if failed:
            recommendations.append(_recommendation(
                "REVIEW",
                "execution",
                f"{failed} failed {label} executions were collected.",
                (
                    f"Review failed {label} executions and identify recurring "
                    "templates or common failure causes."
                ),
            ))

        pending = activity.get("status_counts", {}).get("pending", 0)

        if pending:
            recommendations.append(_recommendation(
                "REVIEW",
                "queue",
                f"{pending} pending {label} executions were collected.",
                (
                    "Review the pending execution queue and confirm that "
                    "execution capacity and scheduling are appropriate."
                ),
            ))

    return recommendations


def _capacity_recommendations(
    controller: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Report instances whose observed capacity is exhausted."""
    recommendations: List[Dict[str, str]] = []
    instances = controller.get("instances", {})

    if instances.get("status") != "COLLECTED":
        return recommendations

    for instance in instances.get("results", []):
        capacity = instance.get("capacity")
        consumed = instance.get("consumed_capacity")

        if not isinstance(capacity, (int, float)):
            continue
        if not isinstance(consumed, (int, float)):
            continue
        if capacity <= 0 or consumed < capacity:
            continue

        hostname = str(instance.get("hostname", instance.get("id")))

        recommendations.append(_recommendation(
            "REVIEW",
            "capacity",
            (
                f"Instance {hostname} reports consumed capacity "
                f"{consumed} against capacity {capacity}."
            ),
            (
                "Review instance workload distribution and available "
                "execution capacity."
            ),
        ))

    return recommendations


def generate_recommendations(
    document: Dict[str, Any],
    statistics: Dict[str, Any],
) -> List[Dict[str, str]]:
    """Generate follow-up actions from directly observed conditions."""
    controller = document.get("controller", {})

    recommendations = _collection_recommendations(controller)
    recommendations.extend(_execution_recommendations(statistics))
    recommendations.extend(_capacity_recommendations(controller))

    return recommendations
