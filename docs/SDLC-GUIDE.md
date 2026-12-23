# Agentic SDLC with Claude Code - Guide

Ported from the GitHub Copilot capstone. Run the commands in order inside Claude Code
(`claude` in this folder); each step ends with human approval.

## Copilot -> Claude Code mapping

| GitHub Copilot | Claude Code equivalent |
|---|---|
| `.github/copilot-instructions.md` | `CLAUDE.md` |
| `.github/agents/*.agent.md` | `.claude/agents/*.md` (subagents with tool allow-lists + model) |
| `.github/prompts/*.prompt.md` | `.claude/commands/*.md` (slash commands) |
| `.github/skills/*/SKILL.md` | `.claude/skills/*/SKILL.md` (unchanged format) |
| Copilot hooks | `.claude/settings.json` + `.claude/hooks/*.py` |
| `.mcp.json` (`epam-kb`) | `.mcp.json` (same; tools are `mcp__epam-kb__*`) |

## Steps

1. `/requirements` - analyst fetches the story from Confluence (needs `CONFLUENCE_PERSONAL_TOKEN` in your environment), asks clarifying questions, writes `docs/requirements.md` after approval.
2. `/architecture` -> `docs/architecture.md`
3. `/design-review` -> `docs/design-review.md`
4. `/implementation-plan` -> `docs/impl-plan.md`
5. `/implement [task ids]` -> code, tests, `docs/verification.md`
6. 7. `/review-verify` -> `docs/code-review.md`, updated verification
8. `/pr-description` -> `docs/pr-description.md`, `CHANGELOG.md`, then PR on approval.

## Hooks (guardrails)

- `guard_bash.py`: denies `git push`, force/hard-reset (`git reset --hard`, forced `clean`/`checkout`), secrets on the command line, printing token env vars, `gh auth token`; asks before `git commit/add` and `gh pr create/merge`.
- `guard_write.py`: denies credentials in written content and `.env` files; asks before editing CODEOWNERS, doc-sync workflows/config, `security.py`. Credential-shaped content under `tests/` is an *ask* (fake fixtures).
- `run_tests.py`: runs the unit suite after any `src/` or `tests/` Python edit and feeds failures back.
- `hook_common.py`: shared helpers (token shapes, payload parsing, decision JSON).
- Wired in `.claude/settings.json` (`PreToolUse` for Bash and write tools, `PostToolUse` for edits). In the session that created them they took effect without a restart; a fresh session reads them at start. They are a best-effort guard, not a security boundary. Because `git push` is denied, the user runs pushes with `! git push ...`. Tests: `tests/test_hooks.py`.

## Notes

- Subagents cannot ask the user questions, so `/requirements` runs the analyst in two phases and the main session does the Q&A.
- The `docs/` content (requirements, architecture, etc.) is carried over from the Copilot run as a baseline; re-run the commands to regenerate with Claude.
- Dropped as Copilot/VS Code-specific: `.github/modernize` hooks and `.vscode/extensions.json`.
