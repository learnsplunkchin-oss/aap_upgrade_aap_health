"""Unit tests for operational statistics."""

import unittest

from aap_health.statistics import calculate_statistics


class StatisticsTests(unittest.TestCase):
    """Verify status and success-rate calculations."""

    def test_job_success_rate_excludes_running_jobs(self):
        document = {
            "controller": {
                "hosts": {"status": "COLLECTED", "results": []},
                "users": {"status": "COLLECTED", "results": []},
                "jobs": {
                    "status": "COLLECTED",
                    "results": [
                        {"id": 1, "status": "successful"},
                        {"id": 2, "status": "failed"},
                        {"id": 3, "status": "running"},
                    ],
                },
                "workflow_jobs": {
                    "status": "COLLECTED",
                    "results": [],
                },
                "project_updates": {
                    "status": "COLLECTED",
                    "results": [],
                },
            }
        }

        result = calculate_statistics(document)
        self.assertEqual(result["jobs"]["completed_count"], 2)
        self.assertEqual(result["jobs"]["success_rate_percent"], 50.0)

    def test_user_active_state_uses_is_active(self):
        document = {
            "controller": {
                "hosts": {"status": "COLLECTED", "results": []},
                "users": {
                    "status": "COLLECTED",
                    "results": [
                        {"is_active": True},
                        {"is_active": False},
                    ],
                },
                "jobs": {"status": "COLLECTED", "results": []},
                "workflow_jobs": {"status": "COLLECTED", "results": []},
                "project_updates": {
                    "status": "COLLECTED",
                    "results": [],
                },
            }
        }

        result = calculate_statistics(document)
        self.assertEqual(result["resources"]["users"]["active"], 1)
        self.assertEqual(result["resources"]["users"]["inactive"], 1)


if __name__ == "__main__":
    unittest.main()
