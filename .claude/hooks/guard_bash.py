"""PreToolUse guard for Bash commands (see docs/SDLC-GUIDE.md).

Denies: git push, force/hard-reset operations, secrets on the command line, and
printing token environment variables. Asks before: git commit, git add, and
gh pr create/merge.

This is a best-effort convenience guard, not a security boundary: it inspects
the command text and can be bypassed (for example by indirection it cannot
see). It never echoes a matched secret value.
"""

from __future__ import annotations

import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hook_common import (  # noqa: E402
    has_token_shape,
    load_payload,
    permission_output,
    pick_decision,
)

SECRET_WORD = r"(?:token|secret|password|passwd|api[_-]?key|credential)"
NOT_A_REFERENCE = r"(?![$%<{])"

LITERAL_SECRET_PATTERNS = (
    (
        re.compile(r"(?i)authorization\s*:\s*(?:bearer|basic|token)\s+" + NOT_A_REFERENCE + r"\S+"),
        "an Authorization header value on the command line",
    ),
    (
        re.compile(
            r"(?i)(?<![\w-])--?(?:token|password|passwd|secret|api-?key|client-?secret|"
            r"access-?token|auth-?token)(?:=|\s+)" + NOT_A_REFERENCE + r"[^\s-]\S*"
        ),
        "a credential passed as a command-line argument",
    ),
    (
        re.compile(
            r"(?i)\b\w*" + SECRET_WORD + r"\w*=[\"']?" + NOT_A_REFERENCE + r"[^\s\"']{3,}"
        ),
        "a credential assigned on the command line",
    ),
    (
        re.compile(
            r"(?i)\$env:\w*" + SECRET_WORD + r"\w*\s*=\s*[\"']?" + NOT_A_REFERENCE + r"[^\s\"']{3,}"
        ),
        "a credential assigned to an environment variable on the command line",
    ),
)
PRINT_SECRET_PATTERN = re.compile(
    r"(?i)\b(?:echo|printf|print|write-output|write-host|cat|type)\b[^\n;&|]*"
    r"(?:\$\{?|\$env:|%)\w*" + SECRET_WORD
)
LIST_ENV_PATTERN = re.compile(r"(?i)\b(?:get-childitem|gci|ls|dir)\s+(?:-path\s+)?env:\s*(?=$|[|;&\n)])")

WRAPPERS = {"sudo", "time", "command", "nohup", "exec"}
SHELLS = {"bash", "sh", "zsh", "pwsh", "powershell", "cmd"}
SHELL_FLAGS = {"-c", "-lc", "-command", "/c"}
GIT_OPTIONS_WITH_ARGUMENT = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
HEREDOC = re.compile(
    r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)",
    re.DOTALL,
)

PUSH_REASON = (
    "git push is blocked by the project guard (CLAUDE.md: never push without explicit "
    "user approval). Ask the user to run it themselves with `! git push ...`."
)


def strip_heredocs(command: str) -> str:
    """Remove heredoc bodies so their text is not mistaken for commands."""
    return HEREDOC.sub(lambda match: match.group(0).split("\n", 1)[0], command)


def split_commands(command: str) -> list[str]:
    """Split a command line on unquoted separators and substitution markers."""
    segments: list[str] = []
    buffer: list[str] = []
    quote: str | None = None
    index = 0
    while index < len(command):
        char = command[index]
        if quote:
            buffer.append(char)
            if char == "\\" and quote == '"' and index + 1 < len(command):
                buffer.append(command[index + 1])
                index += 1
            elif char == quote:
                quote = None
        elif char in "'\"":
            quote = char
            buffer.append(char)
        elif char == "\\" and index + 1 < len(command):
            buffer.append(char)
            buffer.append(command[index + 1])
            index += 1
        elif char in ";\n|&`()":
            segments.append("".join(buffer))
            buffer = []
        else:
            buffer.append(char)
        index += 1
    segments.append("".join(buffer))
    return [segment.strip() for segment in segments if segment.strip()]


def tokenize(segment: str) -> list[str]:
    """Split one command segment into tokens, tolerating unbalanced quotes."""
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def program_name(token: str) -> str:
    """Return the lowercase executable name without directory or .exe."""
    name = re.split(r"[\\/]", token)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def strip_prefixes(tokens: list[str]) -> list[str]:
    """Drop leading VAR=value assignments and transparent wrappers."""
    tokens = list(tokens)
    while tokens and (re.match(r"[A-Za-z_]\w*=", tokens[0]) or tokens[0] in WRAPPERS):
        tokens.pop(0)
    return tokens


def git_subcommand(tokens: list[str]) -> tuple[str, list[str]]:
    """Return (subcommand, arguments) for a tokenised git command."""
    index = 1
    while index < len(tokens) and tokens[index].startswith("-"):
        index += 2 if tokens[index] in GIT_OPTIONS_WITH_ARGUMENT else 1
    if index >= len(tokens):
        return "", []
    return tokens[index], tokens[index + 1 :]


def check_git(tokens: list[str]) -> list[tuple[str, str]]:
    """Return findings for a git command."""
    subcommand, arguments = git_subcommand(tokens)
    force = any(a == "--force" or re.fullmatch(r"-[a-z]*f[a-z]*", a) for a in arguments)
    if subcommand == "push":
        return [("deny", PUSH_REASON)]
    if subcommand == "reset" and "--hard" in arguments:
        return [("deny", "git reset --hard discards work and is blocked by the project guard.")]
    if subcommand in {"clean", "checkout", "switch"} and force:
        return [("deny", f"git {subcommand} with force discards work and is blocked by the project guard.")]
    if subcommand in {"commit", "add"}:
        return [("ask", f"git {subcommand} changes the repository; confirm the user approved it.")]
    return []


def check_gh(tokens: list[str]) -> list[tuple[str, str]]:
    """Return findings for a GitHub CLI command."""
    arguments = tokens[1:]
    if arguments[:2] == ["auth", "token"] or "--show-token" in arguments:
        return [("deny", "This would print a GitHub token and is blocked by the project guard.")]
    if arguments[:2] == ["pr", "create"]:
        return [("ask", "gh pr create publishes a pull request; confirm the user approved it.")]
    if arguments[:2] == ["pr", "merge"]:
        return [("ask", "gh pr merge changes the default branch; confirm the user approved it.")]
    return []


def check_environment_dump(program: str, tokens: list[str]) -> list[tuple[str, str]]:
    """Return findings for commands that print the whole environment or a secret variable."""
    arguments = tokens[1:]
    dumps = (
        program in {"printenv", "env"}
        and not [a for a in arguments if not re.match(r"[A-Za-z_]\w*=", a)]
    ) or (
        program == "printenv" and any(re.search(SECRET_WORD, a, re.IGNORECASE) for a in arguments)
    )
    if dumps:
        return [("deny", "Printing environment variables can expose tokens and is blocked.")]
    return []


def check_segment(segment: str, depth: int) -> list[tuple[str, str]]:
    """Return findings for one command segment."""
    tokens = strip_prefixes(tokenize(segment))
    if tokens and program_name(tokens[0]) == "env":
        tokens = strip_prefixes(tokens[1:]) or ["env"]
    if not tokens:
        return []
    program = program_name(tokens[0])
    findings: list[tuple[str, str]] = []
    if program == "git":
        findings += check_git(tokens)
    elif program == "gh":
        findings += check_gh(tokens)
    findings += check_environment_dump(program, tokens)
    if program in SHELLS and depth < 3:
        for position, token in enumerate(tokens[1:], start=1):
            if token.lower() in SHELL_FLAGS:
                nested = " ".join(tokens[position + 1 :])
                findings += _evaluate(nested, depth + 1)
                break
    return findings


def check_text(command: str) -> list[tuple[str, str]]:
    """Return findings from patterns that apply to the raw command text."""
    findings: list[tuple[str, str]] = []
    for pattern, description in LITERAL_SECRET_PATTERNS:
        if pattern.search(command):
            findings.append(("deny", f"The command contains {description}. Use a trusted environment variable instead."))
    if has_token_shape(command):
        findings.append(("deny", "The command contains a string shaped like a credential or token."))
    if PRINT_SECRET_PATTERN.search(command):
        findings.append(("deny", "The command prints a token or secret environment variable."))
    if LIST_ENV_PATTERN.search(command):
        findings.append(("deny", "Listing every environment variable can expose tokens."))
    return findings


def _evaluate(command: str, depth: int) -> list[tuple[str, str]]:
    stripped = strip_heredocs(command)
    findings = check_text(stripped)
    for segment in split_commands(stripped):
        findings += check_segment(segment, depth)
    return findings


def evaluate_command(command: str) -> tuple[str, str] | None:
    """Return ('deny' | 'ask', reason) for a Bash command, or None to allow it."""
    return pick_decision(_evaluate(command, 0))


def main(stdin=None) -> int:
    """Hook entry point: read the payload, print a decision if one applies."""
    try:
        payload = load_payload(stdin or sys.stdin)
    except ValueError as error:
        print(f"guard_bash: {error}", file=sys.stderr)
        return 1
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return 0
    result = evaluate_command(command)
    if result:
        print(permission_output(*result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
