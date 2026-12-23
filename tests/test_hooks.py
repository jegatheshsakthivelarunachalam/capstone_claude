"""Tests for the Claude Code guard hooks in .claude/hooks (docs/SDLC-GUIDE.md)."""

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / ".claude" / "hooks"

# Fake credentials are assembled at runtime so no secret-shaped literal is committed.
FAKE_GH_TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"
FAKE_AWS_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
FAKE_PRIVATE_KEY = "-----BEGIN " + "PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----"


def load(name):
    sys.path.insert(0, str(HOOKS))
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


common = load("hook_common")
guard_bash = load("guard_bash")
guard_write = load("guard_write")
run_tests = load("run_tests")


def bash_payload(command):
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})


def decision_of(result):
    return result[0] if result else None


class HookCommonTests(unittest.TestCase):
    def test_has_token_shape_detects_known_formats(self):
        for text in (FAKE_GH_TOKEN, FAKE_AWS_KEY, "sk-" + "a" * 24, "xoxb-" + "1" * 12):
            self.assertTrue(common.has_token_shape(f"value {text} end"), text[:6])

    def test_has_token_shape_ignores_ordinary_text(self):
        self.assertFalse(common.has_token_shape("git commit -m 'update docs' ghp_short"))

    def test_load_payload_parses_object(self):
        self.assertEqual(common.load_payload(io.StringIO('{"a": 1}')), {"a": 1})

    def test_load_payload_rejects_invalid_json(self):
        with self.assertRaises(ValueError):
            common.load_payload(io.StringIO("not json"))

    def test_load_payload_rejects_non_object(self):
        with self.assertRaises(ValueError):
            common.load_payload(io.StringIO("[1, 2]"))

    def test_permission_output_formats_decision(self):
        output = json.loads(common.permission_output("deny", "why"))["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertEqual(output["permissionDecisionReason"], "why")

    def test_permission_output_rejects_unknown_decision(self):
        with self.assertRaises(ValueError):
            common.permission_output("allow", "x")

    def test_pick_decision_prefers_deny_over_ask(self):
        self.assertEqual(common.pick_decision([("ask", "a"), ("deny", "d")]), ("deny", "d"))

    def test_pick_decision_returns_ask_without_deny(self):
        self.assertEqual(common.pick_decision([("ask", "a")]), ("ask", "a"))

    def test_pick_decision_returns_none_for_no_findings(self):
        self.assertIsNone(common.pick_decision([]))


class GuardBashHelperTests(unittest.TestCase):
    def test_strip_heredocs_removes_body_but_keeps_command(self):
        command = "git commit -F - <<'EOF'\ngit push now\nEOF\necho done"
        stripped = guard_bash.strip_heredocs(command)
        self.assertNotIn("git push now", stripped)
        self.assertIn("git commit -F -", stripped)
        self.assertIn("echo done", stripped)

    def test_split_commands_splits_on_unquoted_separators(self):
        self.assertEqual(
            guard_bash.split_commands("a && b; c | d\ne"), ["a", "b", "c", "d", "e"]
        )

    def test_split_commands_keeps_quoted_separators(self):
        self.assertEqual(
            guard_bash.split_commands('git commit -m "fix; git push"'),
            ['git commit -m "fix; git push"'],
        )

    def test_split_commands_splits_command_substitution(self):
        self.assertIn("git push", guard_bash.split_commands("echo $(git push)"))

    def test_tokenize_handles_quotes_and_unbalanced_input(self):
        self.assertEqual(guard_bash.tokenize('git commit -m "two words"'), ["git", "commit", "-m", "two words"])
        self.assertEqual(guard_bash.tokenize('echo "unbalanced'), ["echo", '"unbalanced'])

    def test_program_name_strips_directory_and_exe(self):
        self.assertEqual(guard_bash.program_name("C:\\Program Files\\Git\\git.EXE"), "git")
        self.assertEqual(guard_bash.program_name("/usr/bin/git"), "git")

    def test_strip_prefixes_drops_assignments_and_wrappers(self):
        self.assertEqual(guard_bash.strip_prefixes(["A=1", "sudo", "git", "push"]), ["git", "push"])

    def test_git_subcommand_skips_global_options(self):
        self.assertEqual(guard_bash.git_subcommand(["git", "-C", "dir", "push", "x"]), ("push", ["x"]))
        self.assertEqual(guard_bash.git_subcommand(["git", "--no-pager", "log"]), ("log", []))
        self.assertEqual(guard_bash.git_subcommand(["git"]), ("", []))

    def test_check_git_denies_push_and_hard_reset_and_forced_clean(self):
        self.assertEqual(guard_bash.check_git(["git", "push"])[0][0], "deny")
        self.assertEqual(guard_bash.check_git(["git", "push", "--force"])[0][0], "deny")
        self.assertEqual(guard_bash.check_git(["git", "reset", "--hard"])[0][0], "deny")
        self.assertEqual(guard_bash.check_git(["git", "clean", "-fd"])[0][0], "deny")
        self.assertEqual(guard_bash.check_git(["git", "checkout", "--force", "x"])[0][0], "deny")

    def test_check_git_asks_for_commit_and_add_only(self):
        self.assertEqual(guard_bash.check_git(["git", "commit", "-m", "x"])[0][0], "ask")
        self.assertEqual(guard_bash.check_git(["git", "add", "."])[0][0], "ask")
        self.assertEqual(guard_bash.check_git(["git", "status"]), [])
        self.assertEqual(guard_bash.check_git(["git", "reset", "--soft", "HEAD~1"]), [])

    def test_check_gh_rules(self):
        self.assertEqual(guard_bash.check_gh(["gh", "pr", "create"])[0][0], "ask")
        self.assertEqual(guard_bash.check_gh(["gh", "pr", "merge", "1"])[0][0], "ask")
        self.assertEqual(guard_bash.check_gh(["gh", "auth", "token"])[0][0], "deny")
        self.assertEqual(guard_bash.check_gh(["gh", "auth", "status", "--show-token"])[0][0], "deny")
        self.assertEqual(guard_bash.check_gh(["gh", "pr", "view", "1"]), [])

    def test_check_environment_dump_rules(self):
        self.assertEqual(guard_bash.check_environment_dump("printenv", ["printenv"])[0][0], "deny")
        self.assertEqual(guard_bash.check_environment_dump("env", ["env"])[0][0], "deny")
        self.assertEqual(guard_bash.check_environment_dump("printenv", ["printenv", "GH_TOKEN"])[0][0], "deny")
        self.assertEqual(guard_bash.check_environment_dump("printenv", ["printenv", "PATH"]), [])
        self.assertEqual(guard_bash.check_environment_dump("ls", ["ls"]), [])

    def test_check_segment_follows_nested_shell_commands(self):
        findings = guard_bash.check_segment('bash -c "git push origin main"', 0)
        self.assertEqual(decision_of(guard_bash.pick_decision(findings)), "deny")

    def test_check_segment_ignores_empty_input(self):
        self.assertEqual(guard_bash.check_segment("FOO=1", 0), [])

    def test_check_text_flags_secret_arguments_and_assignments(self):
        for command in (
            f"curl -H 'Authorization: Bearer {'x' * 12}' https://example.test",
            "tool --token abcdef123456",
            "export API_PASSWORD=abcdef123456",
            "$env:MY_SECRET = 'abcdef123456'",
            f"echo {FAKE_GH_TOKEN}",
            "echo $GH_TOKEN",
            "Write-Output $env:CONFLUENCE_PERSONAL_TOKEN",
            "Get-ChildItem Env:",
        ):
            self.assertTrue(guard_bash.check_text(command), command)

    def test_check_text_allows_references_and_plain_commands(self):
        for command in (
            "export GH_TOKEN=$GH_TOKEN",
            "tool --token $TOKEN",
            "curl -H 'Authorization: Bearer $TOKEN' https://example.test",
            "python -m unittest discover -s tests -v",
            "gci env:PATH",
            "gh auth status",
        ):
            self.assertEqual(guard_bash.check_text(command), [], command)


class GuardBashDecisionTests(unittest.TestCase):
    def test_denied_commands(self):
        for command in (
            "git push origin main",
            "git -C repo push",
            "git status && git push",
            "echo ok; git reset --hard HEAD~1",
            "bash -c 'git push'",
            "printenv",
            "gh auth token",
        ):
            self.assertEqual(decision_of(guard_bash.evaluate_command(command)), "deny", command)

    def test_ask_commands(self):
        for command in ("git commit -m 'msg'", "git add -A", "gh pr create --title x", "git status && git add ."):
            self.assertEqual(decision_of(guard_bash.evaluate_command(command)), "ask", command)

    def test_allowed_commands(self):
        for command in (
            "git status",
            "git log --oneline",
            "python -m unittest discover -s tests -v",
            "ls -la",
            "gh pr view 1",
            "echo 'the word push in text'",
        ):
            self.assertIsNone(guard_bash.evaluate_command(command), command)

    def test_heredoc_text_is_not_treated_as_a_command(self):
        command = "python - <<'EOF'\nprint('git push')\nEOF"
        self.assertIsNone(guard_bash.evaluate_command(command))

    def test_quoted_commit_message_mentioning_push_is_only_an_ask(self):
        self.assertEqual(decision_of(guard_bash.evaluate_command('git commit -m "no git push here"')), "ask")

    def test_deny_wins_over_ask(self):
        self.assertEqual(decision_of(guard_bash.evaluate_command("git add . && git push")), "deny")

    def test_reason_never_contains_the_secret(self):
        result = guard_bash.evaluate_command(f"echo {FAKE_GH_TOKEN}")
        self.assertNotIn(FAKE_GH_TOKEN, result[1])

    def test_main_prints_decision_for_denied_command(self):
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            code = guard_bash.main(io.StringIO(bash_payload("git push")))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_main_is_silent_for_allowed_command(self):
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            code = guard_bash.main(io.StringIO(bash_payload("git status")))
        self.assertEqual((code, out.getvalue()), (0, ""))

    def test_main_ignores_payload_without_command(self):
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(guard_bash.main(io.StringIO('{"tool_input": {}}')), 0)
            self.assertEqual(guard_bash.main(io.StringIO('{"tool_input": "x"}')), 0)
        self.assertEqual(out.getvalue(), "")

    def test_main_reports_invalid_input_without_blocking(self):
        with patch("sys.stderr", new_callable=io.StringIO) as err:
            code = guard_bash.main(io.StringIO("not json"))
        self.assertEqual(code, 1)
        self.assertIn("guard_bash", err.getvalue())

    def test_script_runs_as_a_subprocess(self):
        completed = subprocess.run(
            [sys.executable, str(HOOKS / "guard_bash.py")],
            input=bash_payload("git push"),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0)
        self.assertEqual(
            json.loads(completed.stdout)["hookSpecificOutput"]["permissionDecision"], "deny"
        )


class GuardWriteTests(unittest.TestCase):
    def test_normalize_path_uses_forward_slashes(self):
        self.assertEqual(guard_write.normalize_path("a\\b\\c.py"), "a/b/c.py")

    def test_is_env_file(self):
        for path in (".env", "C:\\proj\\.env", "x/.env.local", "x/.ENV.production"):
            self.assertTrue(guard_write.is_env_file(path), path)
        for path in (".env.example", "x/.env.sample", "environment.py", "x/dotenv.md"):
            self.assertFalse(guard_write.is_env_file(path), path)

    def test_is_protected(self):
        for path in (
            ".github/CODEOWNERS",
            "C:\\p\\.github\\workflows\\api-doc-sync.yml",
            ".github/workflows/api-doc-sync-report.yml",
            ".github/doc-sync.yml",
            ".github/doc-sync-no-drift.yml",
            "src/api_doc_sync/security.py",
        ):
            self.assertTrue(guard_write.is_protected(path), path)
        for path in (".github/workflows/tests.yml", "src/api_doc_sync/cli.py", "docs/api.md"):
            self.assertFalse(guard_write.is_protected(path), path)

    def test_in_tests(self):
        self.assertTrue(guard_write.in_tests("tests/test_x.py"))
        self.assertTrue(guard_write.in_tests("C:\\p\\tests\\unit\\test_x.py"))
        self.assertFalse(guard_write.in_tests("src/tests_helper.py"))
        self.assertFalse(guard_write.in_tests("src/api_doc_sync/cli.py"))

    def test_looks_like_secret_value(self):
        self.assertTrue(guard_write.looks_like_secret_value("abcd1234efgh5678"))
        self.assertFalse(guard_write.looks_like_secret_value("DOC_SYNC_BEARER_TOKEN"))
        self.assertFalse(guard_write.looks_like_secret_value("onlyletterslongvalue"))
        self.assertFalse(guard_write.looks_like_secret_value("1234567890123456"))

    def test_has_credential(self):
        self.assertTrue(guard_write.has_credential(f"x = '{FAKE_GH_TOKEN}'"))
        self.assertTrue(guard_write.has_credential(FAKE_PRIVATE_KEY))
        self.assertTrue(guard_write.has_credential("password: 'abcd1234efgh5678wxyz'"))
        self.assertFalse(guard_write.has_credential("token: DOC_SYNC_BEARER_TOKEN"))
        self.assertFalse(guard_write.has_credential("token=[REDACTED]"))
        self.assertFalse(guard_write.has_credential("secret_names: {}"))

    def test_written_text_collects_all_edit_shapes(self):
        text = guard_write.written_text(
            {
                "content": "A",
                "new_string": "B",
                "new_source": "C",
                "edits": [{"new_string": "D"}, {"old_string": "x"}, "bad"],
            }
        )
        self.assertEqual(text.split("\n"), ["A", "B", "C", "D"])
        self.assertEqual(guard_write.written_text({"edits": "bad"}), "")

    def test_denies_env_file(self):
        result = guard_write.evaluate_write({"file_path": ".env", "content": "A=1"})
        self.assertEqual(decision_of(result), "deny")

    def test_allows_env_example(self):
        self.assertIsNone(guard_write.evaluate_write({"file_path": ".env.example", "content": "A="}))

    def test_denies_credential_in_source_or_docs(self):
        for path in ("src/x.py", "docs/notes.md"):
            result = guard_write.evaluate_write({"file_path": path, "content": FAKE_GH_TOKEN})
            self.assertEqual(decision_of(result), "deny", path)
            self.assertNotIn(FAKE_GH_TOKEN, result[1])

    def test_asks_for_credential_shaped_fixture_in_tests(self):
        result = guard_write.evaluate_write({"file_path": "tests/test_x.py", "content": FAKE_GH_TOKEN})
        self.assertEqual(decision_of(result), "ask")

    def test_asks_before_editing_protected_files(self):
        result = guard_write.evaluate_write({"file_path": ".github/CODEOWNERS", "content": "* @x"})
        self.assertEqual(decision_of(result), "ask")

    def test_allows_ordinary_edit(self):
        self.assertIsNone(guard_write.evaluate_write({"file_path": "src/x.py", "new_string": "x = 1"}))

    def test_evaluate_write_tolerates_missing_or_odd_path(self):
        self.assertIsNone(guard_write.evaluate_write({"content": "hello"}))
        self.assertIsNone(guard_write.evaluate_write({"file_path": 5, "content": "hello"}))

    def test_main_prints_decision_and_handles_bad_input(self):
        payload = json.dumps({"tool_input": {"file_path": ".env", "content": "A=1"}})
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(guard_write.main(io.StringIO(payload)), 0)
        self.assertEqual(json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"], "deny")
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(guard_write.main(io.StringIO('{"tool_input": "x"}')), 0)
        self.assertEqual(out.getvalue(), "")
        with patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(guard_write.main(io.StringIO("nope")), 1)

    def test_script_runs_as_a_subprocess(self):
        completed = subprocess.run(
            [sys.executable, str(HOOKS / "guard_write.py")],
            input=json.dumps({"tool_input": {"file_path": "x/.env", "content": "A=1"}}),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0)
        self.assertIn('"deny"', completed.stdout)


class RunTestsHookTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.project = self.directory.name

    def payload(self, relative, tool="Edit"):
        return {
            "tool_name": tool,
            "tool_input": {"file_path": str(Path(self.project) / relative)},
            "cwd": self.project,
        }

    def test_should_run_for_python_files_in_src_and_tests(self):
        for relative in ("src/pkg/mod.py", "tests/test_x.py"):
            for tool in ("Write", "Edit", "MultiEdit"):
                self.assertTrue(run_tests.should_run(self.payload(relative, tool), self.project))

    def test_should_not_run_for_other_files_or_tools(self):
        for relative in ("docs/readme.md", "src/data.json", "scripts/x.py"):
            self.assertFalse(run_tests.should_run(self.payload(relative), self.project), relative)
        self.assertFalse(run_tests.should_run(self.payload("src/x.py", "Read"), self.project))
        self.assertFalse(run_tests.should_run({"tool_name": "Edit", "tool_input": "x"}, self.project))
        self.assertFalse(run_tests.should_run({"tool_name": "Edit", "tool_input": {}}, self.project))

    def test_should_not_run_for_files_outside_the_project(self):
        with tempfile.TemporaryDirectory() as other:
            payload = {"tool_name": "Edit", "tool_input": {"file_path": str(Path(other) / "src" / "x.py")}}
            self.assertFalse(run_tests.should_run(payload, self.project))

    def test_run_suite_returns_code_and_output(self):
        runner = Mock(return_value=Mock(returncode=1, stdout="out\n", stderr="err\n"))
        code, output = run_tests.run_suite(self.project, runner)
        self.assertEqual((code, output), (1, "out\nerr\n"))
        command = runner.call_args.args[0]
        self.assertEqual(command[1:], ["-m", "unittest", "discover", "-s", "tests"])
        self.assertEqual(runner.call_args.kwargs["cwd"], self.project)

    def test_run_suite_reports_timeout(self):
        runner = Mock(side_effect=subprocess.TimeoutExpired(cmd="x", timeout=1))
        code, output = run_tests.run_suite(self.project, runner)
        self.assertEqual(code, 1)
        self.assertIn("did not finish", output)

    def test_failure_message_keeps_only_the_tail(self):
        output = "\n".join(f"line {i}" for i in range(200))
        message = run_tests.failure_message("src/x.py", output)
        self.assertIn("src/x.py", message)
        self.assertIn("line 199", message)
        self.assertNotIn("line 10\n", message)

    def test_project_directory_prefers_environment_then_payload(self):
        with patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": "/env"}):
            self.assertEqual(run_tests.project_directory({"cwd": "/payload"}), "/env")
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(run_tests.project_directory({"cwd": "/payload"}), "/payload")
            self.assertTrue(run_tests.project_directory({}))

    def test_main_blocks_with_failure_output(self):
        runner = Mock(return_value=Mock(returncode=1, stdout="FAILED (failures=1)", stderr=""))
        payload = json.dumps(self.payload("src/x.py"))
        with (
            patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": self.project}),
            patch("sys.stdout", new_callable=io.StringIO) as out,
        ):
            code = run_tests.main(io.StringIO(payload), runner)
        result = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(result["decision"], "block")
        self.assertIn("FAILED (failures=1)", result["reason"])

    def test_main_is_silent_when_tests_pass(self):
        runner = Mock(return_value=Mock(returncode=0, stdout="OK", stderr=""))
        payload = json.dumps(self.payload("tests/test_x.py"))
        with (
            patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": self.project}),
            patch("sys.stdout", new_callable=io.StringIO) as out,
        ):
            code = run_tests.main(io.StringIO(payload), runner)
        self.assertEqual((code, out.getvalue()), (0, ""))
        runner.assert_called_once()

    def test_main_skips_unwatched_edits_without_running_tests(self):
        runner = Mock()
        payload = json.dumps(self.payload("docs/x.md"))
        with patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": self.project}):
            self.assertEqual(run_tests.main(io.StringIO(payload), runner), 0)
        runner.assert_not_called()

    def test_main_reports_invalid_input_without_blocking(self):
        with patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(run_tests.main(io.StringIO("nope"), Mock()), 1)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))

    def hook_commands(self, event):
        return [
            (entry["matcher"], hook["command"])
            for entry in self.settings["hooks"][event]
            for hook in entry["hooks"]
        ]

    def test_settings_wire_the_three_documented_hooks(self):
        pre = dict(self.hook_commands("PreToolUse"))
        post = dict(self.hook_commands("PostToolUse"))
        self.assertIn("guard_bash.py", pre["Bash"])
        self.assertIn("guard_write.py", pre["Write|Edit|MultiEdit|NotebookEdit"])
        self.assertIn("run_tests.py", post["Write|Edit|MultiEdit"])

    def test_every_referenced_script_exists(self):
        for event in ("PreToolUse", "PostToolUse"):
            for _, command in self.hook_commands(event):
                name = command.split("/")[-1].rstrip('"')
                self.assertTrue((HOOKS / name).is_file(), name)

    def test_hook_commands_use_the_project_directory_variable(self):
        for event in ("PreToolUse", "PostToolUse"):
            for _, command in self.hook_commands(event):
                self.assertIn("$CLAUDE_PROJECT_DIR", command)

    def test_hooks_contain_no_token_shaped_literals(self):
        for path in HOOKS.glob("*.py"):
            self.assertFalse(common.has_token_shape(path.read_text(encoding="utf-8")), path.name)


if __name__ == "__main__":
    unittest.main()
