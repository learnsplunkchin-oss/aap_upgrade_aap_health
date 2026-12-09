"""Tests for health findings and operational recommendations."""

import unittest

from aap_health.health_checks import assess_health
from aap_health.recommendations import generate_recommendations


class HealthRecommendationTests(unittest.TestCase):
    """Validate conservative health findings and recommendations."""

    def test_failed_jobs_are_detected(self):
        """Failed jobs must generate a health warning."""
        document = {"controller": {"ping": {"status": "COLLECTED"}}}
        statistics = {
            "jobs": {"failed": 2},
            "workflows": {"failed": 0},
        }

        result = assess_health(document, statistics)

        self.assertEqual(result["overall_status"], "REVIEW_REQUIRED")
        self.assertEqual(result["finding_count"], 1)
        self.assertEqual(result["findings"][0]["check"], "jobs_failures")

    def test_failed_workflows_are_detected(self):
        """Failed workflows must generate a separate health warning."""
        document = {"controller": {"ping": {"status": "COLLECTED"}}}
        statistics = {
            "jobs": {"failed": 0},
            "workflows": {"failed": 1},
        }

        result = assess_health(document, statistics)

        self.assertEqual(result["finding_count"], 1)
        self.assertEqual(result["findings"][0]["check"], "workflows_failures")

    def test_unavailable_metrics_are_not_health_faults(self):
        """Unavailable optional metrics must not create health findings."""
        document = {
            "controller": {
                "ping": {"status": "COLLECTED"},
                "jobs": {
                    "status": "COLLECTED",
                    "complete": True,
                },
            },
            "metrics": {"status": "UNAVAILABLE"},
        }

        result = assess_health(document, {"jobs": {}, "workflows": {}})

        self.assertEqual(result["overall_status"], "NO_FINDINGS")

    def test_incomplete_collection_generates_recommendation(self):
        """Incomplete collection must prompt a data-quality review."""
        document = {
            "controller": {
                "hosts": {
                    "status": "COLLECTED",
                    "complete": False,
                },
            },
        }

        result = generate_recommendations(document, {})

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["category"], "collection")

    def test_pending_jobs_generate_queue_recommendation(self):
        """Pending executions must prompt queue review."""
        document = {"controller": {}}
        statistics = {
            "jobs": {
                "failed": 0,
                "status_counts": {"pending": 3},
            },
        }

        result = generate_recommendations(document, statistics)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["category"], "queue")

    def test_exhausted_instance_capacity_generates_recommendation(self):
        """Explicitly exhausted instance capacity must be reported."""
        document = {
            "controller": {
                "instances": {
                    "status": "COLLECTED",
                    "complete": True,
                    "results": [{
                        "id": 1,
                        "hostname": "execution-node-1",
                        "capacity": 100,
                        "consumed_capacity": 100,
                    }],
                },
            },
        }

        result = generate_recommendations(document, {})

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["category"], "capacity")

    def test_missing_capacity_values_do_not_generate_recommendation(self):
        """Missing capacity measurements must not be treated as exhaustion."""
        document = {
            "controller": {
                "instances": {
                    "status": "COLLECTED",
                    "complete": True,
                    "results": [{"id": 1, "hostname": "node-1"}],
                },
            },
        }

        result = generate_recommendations(document, {})

        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
