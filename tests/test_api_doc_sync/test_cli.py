import io
import tempfile
import unittest
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, patch

from src.api_doc_sync.cli import build_arg_parser, build_patch_text, main, run
from src.api_doc_sync.model import CanonicalApiModel, OperationFact
from src.api_doc_sync.config import AuthConfig, DocSyncConfig
from src.api_doc_sync.errors import ArtifactError


class CliTests(unittest.TestCase):
    def test_module_invocation_help_succeeds(self):
        repository = Path(__file__).resolve().parents[2]
        environment = os.environ.copy()
        source = repository / "src"
        environment["PYTHONPATH"] = (
            str(source)
            + (os.pathsep + environment["PYTHONPATH"])
            if environment.get("PYTHONPATH")
            else str(source)
        )

        completed = subprocess.run(
            [sys.executable, "-m", "api_doc_sync", "--help"],
            cwd=repository,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
        )

        self.assertEqual(completed.returncode, 0)
        self.assertIn("API documentation", completed.stdout)
        self.assertEqual(completed.stderr, "")

    def test_argument_parser_defaults(self):
        args = build_arg_parser().parse_args([])
        self.assertEqual(args.config, ".github/doc-sync.yml")
        self.assertIsNone(args.report)
        self.assertIsNone(args.patch)
        self.assertIsNone(args.app_root)

    def test_argument_parser_accepts_protected_config(self):
        args = build_arg_parser().parse_args(
            [
                "--config",
                "pr-app/.github/doc-sync.yml",
                "--protected-config",
                ".github/doc-sync.yml",
            ]
        )
        self.assertEqual(args.config, "pr-app/.github/doc-sync.yml")
        self.assertEqual(args.protected_config, ".github/doc-sync.yml")

    def test_main_passes_both_config_paths_to_runner(self):
        result = Mock(
            exit_code=0,
            report={"has_drift": False},
            baseline_markdown=None,
            candidate_markdown="# API",
        )
        with patch("src.api_doc_sync.cli.run", return_value=result) as runner:
            exit_code = main(
                [
                    "--config",
                    "pr-app/.github/doc-sync.yml",
                    "--protected-config",
                    ".github/doc-sync.yml",
                ]
            )

        self.assertEqual(exit_code, 0)
        runner.assert_called_once_with(
            "pr-app/.github/doc-sync.yml",
            None,
            None,
            None,
            ".github/doc-sync.yml",
        )

    def test_main_reports_unexpected_failure_safely(self):
        with patch("src.api_doc_sync.cli.run", side_effect=RuntimeError("secret response")):
            with patch("sys.stderr") as stderr:
                exit_code = main([])

        self.assertEqual(exit_code, 1)
        output = " ".join(str(call) for call in stderr.method_calls)
        self.assertNotIn("secret response", output)

    def test_report_write_failure_uses_artifact_stage_error(self):
        result = Mock(exit_code=0)
        result.report = {"has_drift": False}
        result.baseline_markdown = None
        result.candidate_markdown = "# API"
        with (
            patch("src.api_doc_sync.cli.run", return_value=result),
            patch(
                "src.api_doc_sync.cli.write_report_json",
                side_effect=ArtifactError("Drift report artifact could not be written."),
            ),
            patch("sys.stderr") as stderr,
        ):
            exit_code = main(["--report", "/tmp/report.json"])
        self.assertEqual(exit_code, 1)
        self.assertNotIn("traceback", " ".join(str(call) for call in stderr.method_calls).lower())

    def test_missing_baseline_returns_failure_and_candidate(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/health", method="GET"),),
            missing_facts=("GET /health: response description",),
        )
        config = Mock(
            startup_command="python app.py",
            openapi_url="http://127.0.0.1/openapi.json",
            health_check_url=None,
            output_path="docs/api.md",
            shell="pwsh",
        )
        lifecycle = Mock()
        with (
            patch("src.api_doc_sync.cli.load_config", return_value=config),
            patch("src.api_doc_sync.cli.ApplicationLifecycle", return_value=lifecycle),
            patch("src.api_doc_sync.cli.retrieve_openapi", return_value=model),
            patch("src.api_doc_sync.cli.render_markdown", return_value="# API Reference"),
            patch("pathlib.Path.exists", return_value=False),
        ):
            result = run()

        lifecycle.start_and_wait.assert_called_once()
        lifecycle.stop.assert_called_once()
        self.assertEqual(result.exit_code, 1)
        self.assertTrue(result.report["missing_baseline"])
        self.assertEqual(
            result.report["missing_facts"],
            ["GET /health: response description"],
        )

    def test_no_drift_returns_success(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/health", method="GET"),),
        )
        candidate = "# API Reference\n"
        config = Mock(
            startup_command="python app.py",
            openapi_url="http://127.0.0.1/openapi.json",
            health_check_url=None,
            output_path="docs/api.md",
            shell="pwsh",
        )
        lifecycle = Mock()
        with tempfile.TemporaryDirectory() as directory:
            baseline = Path(directory) / "docs/api.md"
            baseline.parent.mkdir(parents=True)
            baseline.write_text(candidate, encoding="utf-8")
            config.output_path = str(baseline)
            with (
                patch("src.api_doc_sync.cli.load_config", return_value=config),
                patch("src.api_doc_sync.cli.ApplicationLifecycle", return_value=lifecycle),
                patch("src.api_doc_sync.cli.retrieve_openapi", return_value=model),
                patch("src.api_doc_sync.cli.render_markdown", return_value=candidate),
                patch("src.api_doc_sync.cli.detect_drift") as detect,
            ):
                detect.return_value = Mock(
                    has_drift=False,
                    changed_facts=(),
                    missing_facts=(),
                    path_count=1,
                    schema_count=0,
                )
                result = run()

        self.assertEqual(result.exit_code, 0)

    def test_baseline_root_is_separate_from_app_root(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/health", method="GET"),),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app_root = root / "pr-app"
            baseline_root = root / "base"
            app_root.mkdir()
            (baseline_root / "docs").mkdir(parents=True)
            baseline = baseline_root / "docs" / "api.md"
            baseline.write_text("# API Reference\n", encoding="utf-8")
            config = DocSyncConfig(
                startup_command="python app.py",
                openapi_url="http://127.0.0.1/openapi.json",
                output_path="docs/api.md",
                health_check_url=None,
                shell="pwsh",
                auth=AuthConfig(),
            )
            lifecycle = Mock()
            with (
                patch("src.api_doc_sync.cli.load_config", return_value=config),
                patch("src.api_doc_sync.cli.ApplicationLifecycle", return_value=lifecycle),
                patch("src.api_doc_sync.cli.retrieve_openapi", return_value=model),
                patch("src.api_doc_sync.cli.render_markdown", return_value="# API Reference\n"),
                patch("src.api_doc_sync.cli.detect_drift") as detect,
            ):
                detect.return_value = Mock(
                    has_drift=False,
                    changed_facts=(),
                    missing_facts=(),
                    path_count=1,
                    schema_count=0,
                )
                result = run(
                    "pr-app/.github/doc-sync.yml",
                    str(app_root),
                    str(baseline_root),
                )
            self.assertEqual(result.baseline_markdown, "# API Reference\n")
        lifecycle.stop.assert_called_once()

    def test_app_root_is_used_for_startup_and_baseline(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/health", method="GET"),),
        )
        with tempfile.TemporaryDirectory() as directory:
            app_root = Path(directory)
            baseline = app_root / "docs" / "api.md"
            baseline.parent.mkdir(parents=True)
            candidate = "# API Reference\n"
            baseline.write_text(candidate, encoding="utf-8")
            config = DocSyncConfig(
                startup_command="python app.py",
                openapi_url="http://127.0.0.1/openapi.json",
                output_path="docs/api.md",
                health_check_url=None,
                shell="pwsh",
                auth=AuthConfig(),
            )
            lifecycle = Mock()
            with (
                patch("src.api_doc_sync.cli.load_config", return_value=config),
                patch(
                    "src.api_doc_sync.cli.ApplicationLifecycle",
                    return_value=lifecycle,
                ) as lifecycle_type,
                patch("src.api_doc_sync.cli.retrieve_openapi", return_value=model),
                patch("src.api_doc_sync.cli.render_markdown", return_value=candidate),
                patch("src.api_doc_sync.cli.detect_drift") as detect,
            ):
                detect.return_value = Mock(
                    has_drift=False,
                    changed_facts=(),
                    missing_facts=(),
                    path_count=1,
                    schema_count=0,
                )
                result = run("pr-app/.github/doc-sync.yml", str(app_root))

            lifecycle_type.assert_called_once()
            lifecycle_kwargs = lifecycle_type.call_args.kwargs
            self.assertEqual(lifecycle_kwargs["working_directory"], str(app_root))
            self.assertEqual(result.exit_code, 0)


    def test_pr_candidate_docs_are_validated_separately_from_trusted_baseline(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/health", method="GET"),),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app_root = root / "pr-app"
            baseline_root = root / "baseline"

            (app_root / "docs").mkdir(parents=True)
            (baseline_root / "docs").mkdir(parents=True)

            candidate = "# Updated API Reference\n"
            trusted_baseline = "# Previous API Reference\n"

            (app_root / "docs" / "api.md").write_text(
                candidate, encoding="utf-8"
            )
            (baseline_root / "docs" / "api.md").write_text(
                trusted_baseline, encoding="utf-8"
            )

            config = DocSyncConfig(
                startup_command="python app.py",
                openapi_url="http://127.0.0.1/openapi.json",
                output_path="docs/api.md",
                health_check_url=None,
                shell="pwsh",
                auth=AuthConfig(),
            )

            lifecycle = Mock()
            baseline_drift = Mock(
                has_drift=True,
                changed_facts=("paths",),
                missing_facts=(),
                path_count=1,
                schema_count=0,
                changes={},
            )
            candidate_drift = Mock(
                has_drift=False,
                changed_facts=(),
                missing_facts=(),
                path_count=1,
                schema_count=0,
                changes={},
            )

            with (
                patch("src.api_doc_sync.cli.load_config", return_value=config),
                patch("src.api_doc_sync.cli.ApplicationLifecycle", return_value=lifecycle),
                patch("src.api_doc_sync.cli.retrieve_openapi", return_value=model),
                patch("src.api_doc_sync.cli.render_markdown", return_value=candidate),
                patch(
                    "src.api_doc_sync.cli.detect_drift",
                    side_effect=[baseline_drift, candidate_drift],
                ) as detect,
            ):
                result = run(
                    "pr-app/.github/doc-sync.yml",
                    str(app_root),
                    str(baseline_root),
                )

        self.assertEqual(detect.call_count, 2)
        self.assertEqual(result.exit_code, 1)
        self.assertTrue(result.report["baseline_has_drift"])
        self.assertFalse(result.report["candidate_has_drift"])
        self.assertTrue(result.report["has_drift"])

    def test_pr_candidate_drift_returns_failure_even_when_trusted_baseline_matches(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/health", method="GET"),),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app_root = root / "pr-app"
            baseline_root = root / "baseline"

            (app_root / "docs").mkdir(parents=True)
            (baseline_root / "docs").mkdir(parents=True)

            (app_root / "docs" / "api.md").write_text(
                "# Incorrect PR API Reference\n", encoding="utf-8"
            )
            (baseline_root / "docs" / "api.md").write_text(
                "# Trusted API Reference\n", encoding="utf-8"
            )

            config = DocSyncConfig(
                startup_command="python app.py",
                openapi_url="http://127.0.0.1/openapi.json",
                output_path="docs/api.md",
                health_check_url=None,
                shell="pwsh",
                auth=AuthConfig(),
            )

            lifecycle = Mock()
            baseline_drift = Mock(
                has_drift=False,
                changed_facts=(),
                missing_facts=(),
                path_count=1,
                schema_count=0,
                changes={},
            )
            candidate_drift = Mock(
                has_drift=True,
                changed_facts=("paths",),
                missing_facts=(),
                path_count=1,
                schema_count=0,
                changes={},
            )

            with (
                patch("src.api_doc_sync.cli.load_config", return_value=config),
                patch("src.api_doc_sync.cli.ApplicationLifecycle", return_value=lifecycle),
                patch("src.api_doc_sync.cli.retrieve_openapi", return_value=model),
                patch(
                    "src.api_doc_sync.cli.render_markdown",
                    return_value="# Generated API Reference\n",
                ),
                patch(
                    "src.api_doc_sync.cli.detect_drift",
                    side_effect=[baseline_drift, candidate_drift],
                ),
            ):
                result = run(
                    "pr-app/.github/doc-sync.yml",
                    str(app_root),
                    str(baseline_root),
                )

        self.assertEqual(result.exit_code, 1)
        self.assertTrue(result.report["candidate_has_drift"])
        self.assertTrue(result.report["has_drift"])


def _drift(has_drift=False, missing=(), changes=None):
    return Mock(
        has_drift=has_drift,
        changed_facts=("paths",) if has_drift else (),
        missing_facts=tuple(missing),
        path_count=1,
        schema_count=0,
        changes=changes if changes is not None else {},
    )


def _run_with_docs(baseline_text, candidate_text, baseline_drift, candidate_drift, rendered):
    model = CanonicalApiModel(
        openapi_version="3.1.0",
        operations=(OperationFact(path="/health", method="GET"),),
    )
    config = DocSyncConfig(
        startup_command="python app.py",
        openapi_url="http://127.0.0.1/openapi.json",
        output_path="docs/api.md",
        health_check_url=None,
        shell="pwsh",
        auth=AuthConfig(),
    )
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name, text in (("baseline", baseline_text), ("pr-app", candidate_text)):
            if text is not None:
                (root / name / "docs").mkdir(parents=True)
                (root / name / "docs" / "api.md").write_text(text, encoding="utf-8")
        (root / "pr-app").mkdir(exist_ok=True)
        with (
            patch("src.api_doc_sync.cli.load_config", return_value=config),
            patch("src.api_doc_sync.cli.ApplicationLifecycle", return_value=Mock()),
            patch("src.api_doc_sync.cli.retrieve_openapi", return_value=model),
            patch("src.api_doc_sync.cli.render_markdown", return_value=rendered),
            patch(
                "src.api_doc_sync.cli.detect_drift",
                side_effect=[d for d in (baseline_drift, candidate_drift) if d is not None],
            ),
        ):
            return run(
                "pr-app/.github/doc-sync.yml",
                str(root / "pr-app"),
                str(root / "baseline"),
            )


class MissingFactsAndReportTests(unittest.TestCase):
    def test_missing_fact_without_drift_fails_the_check(self):
        result = _run_with_docs(
            "# A\n", "# A\n",
            _drift(missing=("GET /health: response description",)),
            _drift(missing=("GET /health: response description",)),
            "# A\n",
        )
        self.assertEqual(result.exit_code, 1)
        self.assertFalse(result.report["has_drift"])
        self.assertEqual(len(result.report["missing_facts"]), 1)

    def test_no_missing_fact_and_no_drift_passes(self):
        result = _run_with_docs("# A\n", "# A\n", _drift(), _drift(), "# A\n")
        self.assertEqual(result.exit_code, 0)

    def test_report_contains_baseline_and_candidate_changes(self):
        baseline_changes = {"added_paths": ["/patients"]}
        candidate_changes = {"modified_schemas": ["Patient"]}
        result = _run_with_docs(
            "# A\n", "# B\n",
            _drift(True, changes=baseline_changes),
            _drift(True, changes=candidate_changes),
            "# C\n",
        )
        self.assertEqual(result.report["baseline_changes"], baseline_changes)
        self.assertEqual(result.report["changes"], candidate_changes)

    def test_report_changes_are_empty_without_documents(self):
        result = _run_with_docs(None, None, None, None, "# C\n")
        self.assertEqual(result.report["baseline_changes"], {})
        self.assertEqual(result.report["changes"], {})

    def test_report_replaces_patch_path_with_patch_status(self):
        result = _run_with_docs("# A\n", "# A\n", _drift(), _drift(), "# B\n")
        self.assertNotIn("patch_path", result.report)
        self.assertEqual(result.report["patch_status"], "published")

    def test_patch_status_not_applicable_when_nothing_changes(self):
        result = _run_with_docs("# A\n", "# A\n", _drift(), _drift(), "# A\n")
        self.assertEqual(result.report["patch_status"], "not_applicable")

    def test_patch_status_withheld_for_unsafe_patch(self):
        result = _run_with_docs(
            "# A\n", "# A\n", _drift(True), _drift(),
            "# A\nAuthorization: Bearer raw-token\n",
        )
        self.assertEqual(result.report["patch_status"], "withheld_unsafe")

    def test_patch_diffs_pr_docs_against_live_api_when_only_pr_docs_drift(self):
        # CR-1: baseline matches the live API, the PR's docs/api.md is wrong.
        result = _run_with_docs(
            "# LIVE\n", "# WRONG\n", _drift(), _drift(True), "# LIVE\n"
        )
        self.assertTrue(result.report["candidate_has_drift"])
        self.assertFalse(result.report["baseline_has_drift"])
        self.assertEqual(result.report["patch_status"], "published")
        self.assertIn("-# WRONG", result.patch_text)
        self.assertIn("+# LIVE", result.patch_text)

    def test_no_patch_when_pr_docs_already_match_live_api(self):
        # Stale base, but the PR already updated docs/api.md correctly.
        result = _run_with_docs(
            "# OLD\n", "# LIVE\n", _drift(True), _drift(), "# LIVE\n"
        )
        self.assertTrue(result.report["baseline_has_drift"])
        self.assertEqual(result.report["patch_status"], "not_applicable")
        self.assertEqual(result.patch_text, "")

    def test_patch_is_full_generated_text_when_pr_docs_missing(self):
        result = _run_with_docs("# A\n", None, _drift(), None, "# LIVE\n")
        self.assertTrue(result.report["candidate_missing"])
        self.assertEqual(result.patch_text, "# LIVE\n")
        self.assertEqual(result.report["patch_status"], "published")

    def test_missing_baseline_still_diffs_pr_docs(self):
        result = _run_with_docs(None, "# OLD\n", None, _drift(True), "# NEW\n")
        self.assertTrue(result.report["missing_baseline"])
        self.assertIn("-# OLD", result.patch_text)
        self.assertIn("+# NEW", result.patch_text)

    def test_report_contains_no_temp_path(self):
        result = _run_with_docs("# A\n", "# A\n", _drift(), _drift(), "# B\n")
        self.assertNotIn("api-doc-sync-", str(result.report))


class BuildPatchTextTests(unittest.TestCase):
    def test_returns_generated_text_when_pr_docs_missing(self):
        self.assertEqual(build_patch_text(None, "# New\n"), "# New\n")

    def test_returns_unified_diff_when_pr_docs_exist(self):
        patch_text = build_patch_text("# Old\n", "# New\n")
        self.assertIn("--- a/docs/api.md", patch_text)
        self.assertIn("+# New", patch_text)

    def test_returns_empty_text_when_unchanged(self):
        self.assertEqual(build_patch_text("# Same\n", "# Same\n"), "")


class MainOutputTests(unittest.TestCase):
    def _result(self, **overrides):
        report = {"has_drift": False, "missing_baseline": False}
        report.update(overrides)
        return Mock(
            exit_code=1,
            report=report,
            baseline_markdown=None,
            candidate_markdown="# SECRET-BODY\n",
            patch_text="# SECRET-BODY\n",
        )

    def test_missing_baseline_prints_explicit_message(self):
        with (
            patch("src.api_doc_sync.cli.run", return_value=self._result(missing_baseline=True)),
            patch("sys.stderr", new_callable=io.StringIO) as stderr,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            exit_code = main([])
        self.assertEqual(exit_code, 1)
        self.assertIn("baseline is missing", stderr.getvalue())
        self.assertNotIn("SECRET-BODY", stderr.getvalue())

    def test_present_baseline_prints_no_missing_message(self):
        with (
            patch("src.api_doc_sync.cli.run", return_value=self._result()),
            patch("sys.stderr", new_callable=io.StringIO) as stderr,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            main([])
        self.assertEqual(stderr.getvalue(), "")

    def test_patch_option_writes_safe_patch_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "docs-api.patch"
            with (
                patch("src.api_doc_sync.cli.run", return_value=self._result()),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                main(["--patch", str(target)])
            self.assertEqual(target.read_text(encoding="utf-8"), "# SECRET-BODY\n")

    def test_patch_option_withholds_unsafe_patch(self):
        result = self._result()
        result.patch_text = "Authorization: Bearer raw-token\n"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "docs-api.patch"
            with (
                patch("src.api_doc_sync.cli.run", return_value=result),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                main(["--patch", str(target)])
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
