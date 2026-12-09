"""Tests for report generation and safe JSON persistence."""

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from aap_health.reporting import write_daily_report, write_json


class ReportingTests(unittest.TestCase):
    """Validate report content, output paths, and file handling."""

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.output_dir = self.temporary_directory.name

        self.normalized = {
            "schema_version": "1.0",
            "collection_time": "2026-12-09T10:00:00+00:00",
            "platform": {
                "product": "Ansible Automation Platform",
                "base_url": "https://aap.example.test",
            },
            "controller": {
                "ping": {"status": "COLLECTED"},
                "hosts": {
                    "status": "COLLECTED",
                    "reported_count": 12,
                    "collected_count": 12,
                    "complete": True,
                    "pages": 1,
                    "results": [{
                        "id": 1,
                        "credential": "SECRET_CREDENTIAL_VALUE",
                        "token": "SECRET_API_TOKEN_VALUE",
                        "stdout": "SECRET_JOB_OUTPUT_VALUE",
                    }],
                },
            },
            "metrics": {"status": "UNAVAILABLE"},
        }

        self.statistics = {
            "resources": {"hosts": {"total": 12}},
            "jobs": {"successful": 4, "failed": 1},
        }
        self.health = {
            "overall_status": "REVIEW_REQUIRED",
            "finding_count": 1,
            "findings": [],
        }
        self.recommendations = [{
            "severity": "REVIEW",
            "category": "execution",
            "evidence": "One failed job execution was collected.",
            "action": "Review the failed execution.",
        }]

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_daily_and_latest_reports_contain_recommendations(self):
        """Both report copies must contain the same recommendations."""
        daily_path = write_daily_report(
            self.output_dir,
            self.normalized,
            self.statistics,
            self.health,
            self.recommendations,
        )
        latest_path = (
            Path(self.output_dir)
            / "latest"
            / "health_summary.json"
        )

        self.assertEqual(
            daily_path,
            str(Path(self.output_dir) / "daily" / "2026-12-09.json"),
        )
        self.assertTrue(latest_path.is_file())

        daily = json.loads(Path(daily_path).read_text(encoding="utf-8"))
        latest = json.loads(latest_path.read_text(encoding="utf-8"))

        self.assertEqual(daily["recommendations"], self.recommendations)
        self.assertEqual(latest, daily)
        self.assertEqual(daily["health"], self.health)
        self.assertEqual(daily["statistics"], self.statistics)

    def test_report_excludes_raw_resource_records_and_secrets(self):
        """Dashboard reports must not copy raw records or secret fields."""
        daily_path = write_daily_report(
            self.output_dir,
            self.normalized,
            self.statistics,
            self.health,
            self.recommendations,
        )
        report_text = Path(daily_path).read_text(encoding="utf-8")

        self.assertNotIn("SECRET_CREDENTIAL_VALUE", report_text)
        self.assertNotIn("SECRET_API_TOKEN_VALUE", report_text)
        self.assertNotIn("SECRET_JOB_OUTPUT_VALUE", report_text)
        self.assertNotIn('"results"', report_text)
        self.assertNotIn('"stdout"', report_text)
        self.assertIn('"collected_count": 12', report_text)

    def test_missing_recommendations_default_to_empty_list(self):
        """Existing callers can omit the optional recommendation argument."""
        daily_path = write_daily_report(
            self.output_dir,
            self.normalized,
            self.statistics,
            self.health,
        )

        report = json.loads(Path(daily_path).read_text(encoding="utf-8"))

        self.assertEqual(report["recommendations"], [])

    def test_write_json_replaces_existing_file_atomically(self):
        """A replacement must leave valid JSON and no temporary file."""
        destination = Path(self.output_dir) / "nested" / "report.json"
        destination.parent.mkdir(parents=True)
        destination.write_text('{"old": true}\n', encoding="utf-8")

        write_json(str(destination), {"new": True})

        self.assertEqual(
            json.loads(destination.read_text(encoding="utf-8")),
            {"new": True},
        )
        self.assertFalse(destination.with_suffix(".json.tmp").exists())

    @unittest.skipUnless(os.name == "posix", "POSIX permissions required")
    def test_write_json_sets_restrictive_file_permissions(self):
        """Persisted JSON files must be created with mode 0640."""
        destination = Path(self.output_dir) / "permissions.json"

        write_json(str(destination), {"status": "ok"})

        permissions = stat.S_IMODE(destination.stat().st_mode)
        self.assertEqual(permissions, 0o640)


if __name__ == "__main__":
    unittest.main()
