"""PostToolUse hook: run the unit suite after a Python edit in src/ or tests/.

If the suite fails, the failure tail is fed back to Claude so it can fix the
problem. Passing runs are silent. See docs/SDLC-GUIDE.md.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hook_common import load_payload  # noqa: E402

WATCHED_TOOLS = {"Write", "Edit", "MultiEdit"}
WATCHED_DIRECTORIES = {"src", "tests"}
TEST_COMMAND = ["-m", "unittest", "discover", "-s", "tests"]
TIMEOUT_SECONDS = 280
MAX_TAIL_LINES = 60
MAX_TAIL_CHARS = 4000


def should_run(payload: dict, project_dir: str) -> bool:
    """Return True when the tool call edited a Python file under src/ or tests/."""
    if payload.get("tool_name") not in WATCHED_TOOLS:
        return False
    tool_input = payload.get("tool_input")
    path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(path, str) or not path.endswith(".py"):
        return False
    try:
        relative = Path(path).resolve().relative_to(Path(project_dir).resolve())
    except ValueError:
        return False
    return bool(relative.parts) and relative.parts[0] in WATCHED_DIRECTORIES


def run_suite(project_dir: str, runner=subprocess.run) -> tuple[int, str]:
    """Run the unit suite and return (exit code, combined output)."""
    try:
        completed = runner(
            [sys.executable, *TEST_COMMAND],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return 1, f"The unit suite did not finish within {TIMEOUT_SECONDS} seconds."
    return completed.returncode, (completed.stdout or "") + (completed.stderr or "")


def failure_message(path: str, output: str) -> str:
    """Return the text fed back to Claude after a failing run."""
    tail = "\n".join(output.strip().splitlines()[-MAX_TAIL_LINES:])[-MAX_TAIL_CHARS:]
    return f"The unit suite failed after editing {path}. Fix it before continuing.\n\n{tail}"


def project_directory(payload: dict) -> str:
    """Return the project directory from the environment, the payload, or the cwd."""
    return os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()


def main(stdin=None, runner=subprocess.run) -> int:
    """Hook entry point: run the suite for a watched edit and report failures."""
    try:
        payload = load_payload(stdin or sys.stdin)
    except ValueError as error:
        print(f"run_tests: {error}", file=sys.stderr)
        return 1
    project_dir = project_directory(payload)
    if not should_run(payload, project_dir):
        return 0
    code, output = run_suite(project_dir, runner)
    if code != 0:
        path = payload["tool_input"]["file_path"]
        print(json.dumps({"decision": "block", "reason": failure_message(path, output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
