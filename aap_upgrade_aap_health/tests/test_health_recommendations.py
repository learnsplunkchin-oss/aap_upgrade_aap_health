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

    def test_empty_complete_activity_window_is_explicit(self):
        """Zero activity must not be presented as proof of environment health."""
        document = {
            "controller": {
                "ping": {"status": "COLLECTED"},
                "jobs": {
                    "status": "COLLECTED",
                    "complete": True,
                },
                "workflow_jobs": {
                    "status": "COLLECTED",
                    "complete": True,
                },
            },
        }
        statistics = {
            "jobs": {"total": 0},
            "workflows": {"total": 0},
        }

        result = assess_health(document, statistics)

        self.assertEqual(result["overall_status"], "NO_FINDINGS")
        self.assertEqual(result["activity_status"], "NO_ACTIVITY")
        self.assertIn("does not establish", result["activity_message"])

    def test_activity_present_is_reported(self):
        """Collected executions must be identified as activity present."""
        document = {
            "controller": {
                "jobs": {
                    "status": "COLLECTED",
                    "complete": True,
                },
                "workflow_jobs": {
                    "status": "COLLECTED",
                    "complete": True,
                },
            },
        }
        statistics = {
            "jobs": {"total": 2},
            "workflows": {"total": 1},
        }

        result = assess_health(document, statistics)

        self.assertEqual(result["activity_status"], "ACTIVITY_PRESENT")
        self.assertIn(
            "3 job and workflow executions",
            result["activity_message"],
        )

    def test_empty_activity_with_unavailable_collection_is_incomplete(self):
        """Unavailable activity data must not be mistaken for zero activity."""
        document = {
            "controller": {
                "jobs": {
                    "status": "COLLECTED",
                    "complete": True,
                },
                "workflow_jobs": {
                    "status": "UNAVAILABLE",
                    "complete": False,
                },
            },
        }
        statistics = {
            "jobs": {"total": 0},
            "workflows": {"total": 0},
        }

        result = assess_health(document, statistics)

        self.assertEqual(
            result["activity_status"],
            "DATA_INCOMPLETE",
        )

    def test_partial_activity_is_reported(self):
        """Available records must be distinguished from incomplete coverage."""
        document = {
            "controller": {
                "jobs": {
                    "status": "COLLECTED",
                    "complete": True,
                },
                "workflow_jobs": {
                    "status": "UNAVAILABLE",
                    "complete": False,
                },
            },
        }
        statistics = {
            "jobs": {"total": 2},
            "workflows": {"total": 0},
        }

        result = assess_health(document, statistics)

        self.assertEqual(result["activity_status"], "PARTIAL_DATA")

    def test_missing_activity_resources_are_unknown(self):
        """Missing collection metadata must remain explicitly unknown."""
        result = assess_health(
            {"controller": {"ping": {"status": "COLLECTED"}}},
            {"jobs": {}, "workflows": {}},
        )

        self.assertEqual(result["activity_status"], "UNKNOWN")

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
