import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKFLOW = HERE.parents[1] / ".github" / "workflows" / "api-doc-sync-report.yml"
HARNESS = HERE / "reporter_harness.js"

CATEGORIES = [
    f"{kind}_{entity}"
    for kind in ("added", "removed", "modified")
    for entity in ("paths", "operations", "schemas", "schema_fields")
]


def valid_report(**overrides):
    report = {
        "baseline_changes": {},
        "baseline_has_drift": False,
        "candidate_has_drift": False,
        "candidate_missing": False,
        "changed_facts": [],
        "changes": {},
        "has_drift": False,
        "missing_baseline": False,
        "missing_facts": [],
        "patch_status": "not_applicable",
        "path_count": 1,
        "schema_count": 1,
    }
    report.update(overrides)
    return report


@unittest.skipUnless(shutil.which("node"), "Node.js is not available")
class ReporterScriptTests(unittest.TestCase):
    def run_reporter(self, report, conclusion="failure"):
        with tempfile.TemporaryDirectory() as directory:
            target = "none"
            if report is not None:
                target = str(Path(directory) / "report.json")
                Path(target).write_text(json.dumps(report), encoding="utf-8")
            completed = subprocess.run(
                ["node", str(HARNESS), str(WORKFLOW), target, conclusion],
                capture_output=True,
                text=True,
                timeout=60,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def drift_report(self, **overrides):
        changes = {name: [] for name in CATEGORIES}
        changes["added_paths"] = ["/private-path-name"]
        changes["modified_schema_fields"] = {"Patient": ["email", "phone"]}
        values = {
            "baseline_has_drift": True,
            "has_drift": True,
            "changed_facts": ["paths"],
            "baseline_changes": changes,
            "patch_status": "published",
        }
        values.update(overrides)
        return valid_report(**values)

    def test_comment_shows_category_counts_for_both_comparisons(self):
        body = self.run_reporter(self.drift_report())["body"]
        self.assertIn("Baseline changes", body)
        self.assertIn("Candidate changes", body)
        self.assertIn("paths: added 1, removed 0, modified 0", body)
        self.assertIn("schema fields: added 0, removed 0, modified 2", body)

    def test_comment_never_contains_names_from_the_report(self):
        body = self.run_reporter(self.drift_report())["body"]
        for name in ("/private-path-name", "Patient", "email"):
            self.assertNotIn(name, body)

    def test_published_patch_is_linked(self):
        body = self.run_reporter(self.drift_report())["body"]
        self.assertIn("[Suggested patch]", body)
        self.assertIn("- Patch: available", body)

    def test_withheld_patch_is_explained_and_not_linked(self):
        body = self.run_reporter(self.drift_report(patch_status="withheld_unsafe"))["body"]
        self.assertNotIn("[Suggested patch]", body)
        self.assertIn("withheld because it could not be safely sanitized", body)

    def test_not_applicable_patch_is_not_linked(self):
        body = self.run_reporter(valid_report(), "success")["body"]
        self.assertNotIn("[Suggested patch]", body)
        self.assertIn("- Patch: not applicable", body)

    def test_clean_report_passes_without_failure(self):
        result = self.run_reporter(valid_report(), "success")
        self.assertNotIn("failed", result)
        self.assertIn("up to date", result["body"])

    def test_legacy_patch_path_key_is_rejected(self):
        report = valid_report()
        del report["patch_status"]
        report["patch_path"] = "C:/runner/temp/docs-api.patch"
        result = self.run_reporter(report)
        self.assertIn("failed", result)
        self.assertIn("unavailable or invalid", result["body"])

    def test_unknown_patch_status_is_rejected(self):
        result = self.run_reporter(valid_report(patch_status="anything"))
        self.assertIn("failed", result)

    def test_unknown_change_category_is_rejected(self):
        result = self.run_reporter(valid_report(baseline_changes={"evil": []}))
        self.assertIn("failed", result)

    def test_inconsistent_aggregate_drift_is_rejected(self):
        result = self.run_reporter(
            valid_report(baseline_has_drift=True, has_drift=False)
        )
        self.assertIn("failed", result)

    def test_missing_report_shows_no_zero_counts(self):
        result = self.run_reporter(None)
        self.assertIn("failed", result)
        self.assertNotIn("Baseline changes", result["body"])
        self.assertIn("- Patch: unknown", result["body"])

    def test_harness_refuses_ambiguous_script_steps(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        text += (
            "\n      - uses: actions/github-script@v7\n"
            "        with:\n          script: |\n            return 1;\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            workflow = Path(directory) / "two-steps.yml"
            workflow.write_text(text, encoding="utf-8")
            completed = subprocess.run(
                ["node", str(HARNESS), str(workflow), "none", "failure"],
                capture_output=True,
                text=True,
                timeout=60,
            )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("exactly one github-script step", completed.stderr)


if __name__ == "__main__":
    unittest.main()
