"""Tests for AAP dashboard statistics."""

import unittest

from aap_health.statistics import calculate_statistics


class DashboardStatisticsTests(unittest.TestCase):
    """Validate dashboard calculations using representative API data."""

    @staticmethod
    def make_document():
        """Build a normalized document without making API requests."""
        return {
            "controller": {
                "hosts": {
                    "status": "COLLECTED",
                    "reported_count": 10,
                    "collected_count": 2,
                    "complete": False,
                    "results": [
                        {"id": 1, "name": "host-one", "enabled": True},
                        {"id": 2, "name": "host-two", "enabled": False},
                    ],
                },
                "users": {
                    "status": "COLLECTED",
                    "reported_count": 3,
                    "collected_count": 3,
                    "complete": True,
                    "results": [
                        {"id": 1, "username": "active-user", "is_active": True},
                        {"id": 2, "username": "inactive-user", "is_active": False},
                        {"id": 3, "username": "unknown-user"},
                    ],
                },
                "jobs": {
                    "status": "COLLECTED",
                    "reported_count": 3,
                    "collected_count": 3,
                    "complete": True,
                    "results": [
                        {
                            "id": 101,
                            "status": "successful",
                            "started": "2026-12-08T09:00:00Z",
                            "elapsed": 12.5,
                            "summary_fields": {
                                "job_template": {"id": 11, "name": "Deploy"},
                                "project": {"id": 21, "name": "Platform"},
                            },
                        },
                        {
                            "id": 102,
                            "status": "failed",
                            "started": "2026-12-08T10:00:00Z",
                            "elapsed": 20.0,
                            "summary_fields": {
                                "job_template": {"id": 12, "name": "Patch"},
                                "project": {"id": 22, "name": "Security"},
                            },
                        },
                        {
                            "id": 103,
                            "status": "running",
                            "started": "2026-12-09T08:00:00Z",
                            "summary_fields": {
                                "job_template": {"id": 11, "name": "Deploy"},
                                "project": {"id": 21, "name": "Platform"},
                            },
                        },
                    ],
                },
                "workflow_jobs": {
                    "status": "COLLECTED",
                    "reported_count": 2,
                    "collected_count": 2,
                    "complete": True,
                    "results": [
                        {
                            "id": 201,
                            "status": "successful",
                            "started": "2026-12-08T11:00:00Z",
                            "elapsed": 30.0,
                            "summary_fields": {
                                "workflow_job_template": {
                                    "id": 31,
                                    "name": "Release workflow",
                                }
                            },
                        },
                        {
                            "id": 202,
                            "status": "failed",
                            "started": "2026-12-08T12:00:00Z",
                            "elapsed": 15.0,
                            "summary_fields": {
                                "workflow_job_template": {
                                    "id": 32,
                                    "name": "Rollback workflow",
                                }
                            },
                        },
                    ],
                },
                "project_updates": {
                    "status": "COLLECTED",
                    "reported_count": 0,
                    "collected_count": 0,
                    "complete": True,
                    "results": [],
                },
            }
        }

    def test_partial_resource_total_preserves_completeness(self):
        """A partial collection must not be presented as a complete total."""
        result = calculate_statistics(self.make_document())
        hosts = result["resources"]["hosts"]

        self.assertEqual(hosts["total"], 10)
        self.assertEqual(hosts["collected"], 2)
        self.assertFalse(hosts["complete"])
        self.assertEqual(hosts["enabled"], 1)
        self.assertEqual(hosts["disabled"], 1)

    def test_job_success_rate_excludes_running_jobs(self):
        """Running jobs must not enter the completed-job denominator."""
        result = calculate_statistics(self.make_document())
        jobs = result["jobs"]

        self.assertEqual(jobs["total"], 3)
        self.assertEqual(jobs["completed_count"], 2)
        self.assertEqual(jobs["successful"], 1)
        self.assertEqual(jobs["failed"], 1)
        self.assertEqual(jobs["running"], 1)
        self.assertEqual(jobs["success_rate_percent"], 50.0)

    def test_workflow_statistics_are_separate_from_job_statistics(self):
        """Workflow parent records must have their own counts and rankings."""
        result = calculate_statistics(self.make_document())

        self.assertEqual(result["jobs"]["total"], 3)
        self.assertEqual(result["workflows"]["total"], 2)
        self.assertEqual(result["workflows"]["successful"], 1)
        self.assertEqual(result["workflows"]["failed"], 1)
        self.assertEqual(
            result["workflows"]["top_successful_templates"],
            [{"name": "Release workflow", "executions": 1}],
        )

    def test_daily_trend_and_duration_summary(self):
        """Daily trends and durations must be derived from execution records."""
        result = calculate_statistics(self.make_document())
        jobs = result["jobs"]

        self.assertEqual(len(jobs["daily_trend"]), 2)
        self.assertEqual(jobs["daily_trend"][0]["date"], "2026-12-08")
        self.assertEqual(jobs["daily_trend"][0]["total"], 2)
        self.assertEqual(jobs["daily_trend"][0]["successful"], 1)
        self.assertEqual(jobs["daily_trend"][0]["failed"], 1)
        self.assertEqual(jobs["duration"]["count"], 2)
        self.assertEqual(jobs["duration"]["average_seconds"], 16.25)
        self.assertEqual(jobs["duration"]["maximum_seconds"], 20.0)

    def test_top_successful_projects_and_templates(self):
        """Rankings must use successful ordinary jobs only."""
        result = calculate_statistics(self.make_document())

        self.assertEqual(
            result["jobs"]["top_successful_templates"],
            [{"name": "Deploy", "executions": 1}],
        )
        self.assertEqual(
            result["jobs"]["top_successful_projects"],
            [{"name": "Platform", "successful_executions": 1}],
        )

    def test_activity_resources_include_collection_completeness(self):
        """Activity resources must expose their collection metadata."""
        result = calculate_statistics(self.make_document())

        self.assertEqual(
            result["resources"]["jobs"],
            {
                "total": 3,
                "collected": 3,
                "complete": True,
                "status": "COLLECTED",
            },
        )
        self.assertEqual(
            result["resources"]["workflow_jobs"]["total"],
            2,
        )
        self.assertTrue(
            result["resources"]["workflow_jobs"]["complete"]
        )
        self.assertEqual(
            result["resources"]["project_updates"]["total"],
            0,
        )

    def test_user_activity_uses_is_active(self):
        """User activity must use the API is_active field."""
        result = calculate_statistics(self.make_document())
        users = result["resources"]["users"]

        self.assertEqual(users["active"], 1)
        self.assertEqual(users["inactive"], 1)


if __name__ == "__main__":
    unittest.main()
