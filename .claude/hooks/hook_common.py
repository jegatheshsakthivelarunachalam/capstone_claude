"""Shared helpers for the Claude Code guard hooks (see docs/SDLC-GUIDE.md)."""

from __future__ import annotations

import json
import re
from typing import IO

# Shapes of common credentials. Matched values are never echoed back.
TOKEN_PATTERNS = (
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
)


def has_token_shape(text: str) -> bool:
    """Return True when text contains a string shaped like a credential."""
    return any(pattern.search(text) for pattern in TOKEN_PATTERNS)


def load_payload(stream: IO[str]) -> dict:
    """Parse the hook JSON from stdin; raise ValueError if it is not an object."""
    try:
        payload = json.loads(stream.read())
    except json.JSONDecodeError:
        raise ValueError("hook input is not valid JSON") from None
    if not isinstance(payload, dict):
        raise ValueError("hook input is not a JSON object")
    return payload


def permission_output(decision: str, reason: str) -> str:
    """Return the PreToolUse JSON for a 'deny' or 'ask' decision."""
    if decision not in {"deny", "ask"}:
        raise ValueError("decision must be 'deny' or 'ask'")
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": reason,
            }
        }
    )


def pick_decision(findings: list[tuple[str, str]]) -> tuple[str, str] | None:
    """Return the first 'deny' finding, else the first 'ask', else None."""
    for wanted in ("deny", "ask"):
        for decision, reason in findings:
            if decision == wanted:
                return decision, reason
    return None
