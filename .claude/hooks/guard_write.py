"""PreToolUse guard for file writes and edits (see docs/SDLC-GUIDE.md).

Denies: credentials in written content and writes to .env files. Asks before
editing the API sync security controls (CODEOWNERS, the doc-sync workflows and
configuration, and src/api_doc_sync/security.py).

Credential-shaped content inside tests/ is a question, not a denial, because the
test suite seeds fake secrets to prove redaction. A matched value is never echoed.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hook_common import (  # noqa: E402
    has_token_shape,
    load_payload,
    permission_output,
    pick_decision,
)

ENV_EXAMPLES = {".env.example", ".env.sample", ".env.template"}
PROTECTED_PATTERNS = (
    re.compile(r"(^|/)\.github/CODEOWNERS$", re.IGNORECASE),
    re.compile(r"(^|/)\.github/workflows/api-doc-sync[^/]*\.ya?ml$", re.IGNORECASE),
    re.compile(r"(^|/)\.github/doc-sync[^/]*\.ya?ml$", re.IGNORECASE),
    re.compile(r"(^|/)src/api_doc_sync/security\.py$", re.IGNORECASE),
)
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
KEY_VALUE = re.compile(
    r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|client[_-]?secret|access[_-]?token)"
    r"[\"']?\s*[:=]\s*[\"']?([A-Za-z0-9/+_=-]{16,})"
)


def normalize_path(path: str) -> str:
    """Return the path with forward slashes."""
    return path.replace("\\", "/")


def is_env_file(path: str) -> bool:
    """Return True for .env files that may hold real secrets."""
    name = normalize_path(path).rsplit("/", 1)[-1].lower()
    return (name == ".env" or name.startswith(".env.")) and name not in ENV_EXAMPLES


def is_protected(path: str) -> bool:
    """Return True for files that hold the API sync security controls."""
    normalized = normalize_path(path)
    return any(pattern.search(normalized) for pattern in PROTECTED_PATTERNS)


def in_tests(path: str) -> bool:
    """Return True for files under a tests/ directory."""
    return "tests" in normalize_path(path).lower().split("/")[:-1]


def looks_like_secret_value(value: str) -> bool:
    """Heuristic: long, mixed letters and digits, and not an ALL_CAPS variable name."""
    if re.fullmatch(r"[A-Z0-9_]+", value):
        return False
    return any(c.isdigit() for c in value) and any(c.isalpha() for c in value)


def has_credential(content: str) -> bool:
    """Return True when content contains something shaped like a credential."""
    if has_token_shape(content) or PRIVATE_KEY.search(content):
        return True
    return any(looks_like_secret_value(match) for match in KEY_VALUE.findall(content))


def written_text(tool_input: dict) -> str:
    """Collect the text a Write, Edit, MultiEdit, or NotebookEdit call would add."""
    parts: list[str] = []
    for key in ("content", "new_string", "new_source"):
        value = tool_input.get(key)
        if isinstance(value, str):
            parts.append(value)
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        for edit in edits:
            if isinstance(edit, dict) and isinstance(edit.get("new_string"), str):
                parts.append(edit["new_string"])
    return "\n".join(parts)


def evaluate_write(tool_input: dict) -> tuple[str, str] | None:
    """Return ('deny' | 'ask', reason) for a write, or None to allow it."""
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not isinstance(path, str):
        path = ""
    findings: list[tuple[str, str]] = []
    if path and is_env_file(path):
        findings.append(("deny", "Writing .env files is blocked; credentials come from trusted environment variables."))
    if has_credential(written_text(tool_input)):
        if in_tests(path):
            findings.append(("ask", "The content looks like a credential. Confirm it is a fake test fixture."))
        else:
            findings.append(("deny", "The content contains something shaped like a credential or token. Remove it."))
    if path and is_protected(path):
        findings.append(("ask", "This file holds the API sync security controls; confirm the user approved the change."))
    return pick_decision(findings)


def main(stdin=None) -> int:
    """Hook entry point: read the payload, print a decision if one applies."""
    try:
        payload = load_payload(stdin or sys.stdin)
    except ValueError as error:
        print(f"guard_write: {error}", file=sys.stderr)
        return 1
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    result = evaluate_write(tool_input)
    if result:
        print(permission_output(*result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
