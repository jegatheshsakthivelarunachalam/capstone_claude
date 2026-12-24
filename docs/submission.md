# Capstone Submission Summary

## 1. Repository

- Repository: https://github.com/jegatheshsakthivelarunachalam/capstone_claude
- Final `main` commit: `8b6233e` ("Add PR #4 demo note to submission summary"; the last content change to this file)

## 2. Pull request evidence trail

| PR | Merge commit | Content | Evidence |
|---|---|---|---|
| #1 | `18ff7d2` | Core SDLC pipeline work: API Documentation Sync report detail, patch status and patch base fixes (requirements, architecture, design review, plan, implementation, review, PR description) | Hosted CI in `docs/verification.md` sections K-M: drift case (sync step exit 1 with `has_drift: true`, reporter comment posted) and no-drift case (sync run success, `has_drift: false`, reporter comment updated in place) |
| #2 | `cb77264` | `.claude/hooks/` (`guard_bash.py`, `guard_write.py`, `run_tests.py`, `hook_common.py`), `.claude/settings.json`, `tests/test_hooks.py` (69 tests), dependency vulnerability check (resolves OQ-5) | Hosted `Tests` workflow passed on Python 3.10 and 3.14 (push and pull_request); results posted as PR comments |
| #3 | `873c8c6` | Verification record for `main` after PR #2 (`docs/verification.md` section O) | Hosted `Tests` workflow passed on Python 3.10 and 3.14; results posted as a PR comment |

The follow-up commit `3bb0c63` (section O re-run record) was committed directly to `main` at the user's request.

The commit `d9c989a` (committed directly to `main`, not a PR) redacted an internal knowledge-base URL containing a personal email address from `docs/requirements.md` and `.claude/agents/requirements-analyst.md`, replacing it with a placeholder. The page title and page ID were kept. Earlier commits in the git history still contain the original URL; history was not rewritten.

PR #4 was a demo-only draft PR, **closed without merging** (its branch was deleted). It showed the sync reporter's drift and in-place update behavior on one PR: round 1 with `--demo-drift` failed the sync check (run 51528488127) and created one bot comment; round 2 without it passed (run 51531896893) and the same comment (`8023790411`) was edited to "up to date", with no second comment. Details are in the closing comment on PR #4.

Dependency check (OSV, exact name and version; `pip_audit` not installed): `PyYAML` 6.0.5 and 6.0.2 have 0 advisories. The `setuptools>=69` build floor (CR-10) and the local `pip 25.2` (CR-11) have advisories; nothing was changed.

## 3. Verification summary

- Full suite on `main` at `873c8c6`: `python -m unittest discover -s tests -v` ran **293 tests in 11.1s, OK, exit code 0**. The `{"has_drift": false}` and `Technical Profile generated.` lines in the output are expected test output.
- Integration suite on `main` at `cb77264`: 7 tests, OK. It was not re-run at `873c8c6`.
- Full record and commands: `docs/verification.md` (section O for `main`).
- Not run on `main`: hosted CI for the merge commits themselves, `compileall`, YAML/JSON validation.

## 4. Known limitations (open or deferred, from `docs/code-review.md`)

| ID | Status | Item |
|---|---|---|
| OQ-6 | Open, undecided | `fetch_artifact.py` is unused |
| OQ-7 | Open, undecided | Artifact filename is `api-doc-sync-report.json`; the architecture names `api-doc-sync-summary.json` |
| CR-5 | Low, open (accepted by design) | Reporter validates change categories and counts, not item types inside each list; items are never rendered |
| CR-6 | Info, open | No explicit message for a missing PR candidate document (`candidate_missing`) |
| CR-7 | Info, open | AC-S5 (no secret in `startup_command`/argv) is covered only indirectly; no test inspects `startup_command` content |

Also recorded: CR-10 and CR-11 (dependency advisories above, unchanged) and CR-12 (the hooks are a best-effort guard, not a security boundary; only the `git push` deny was observed live).

**Branch protection note:** the `API Documentation Sync` workflow is path-filtered (`src/**`, `docs/api.md`, `requirements.txt` and similar). It did not run on PR #2 or PR #3 because they touched none of those paths. Branch protection that requires the sync check has not been configured. If it is, PRs that skip the workflow would wait on a check that never starts, so the path filter would need to be removed or the check left non-required.

## 5. Agentic SDLC pipeline (from `CLAUDE.md`)

Each step is a slash command in `.claude/commands/` with an approval gate before the next step.

| Step | Name | Slash command | Output in the repo |
|---|---|---|---|
| 1 | Requirements | `/requirements` | `docs/requirements.md` |
| 2 | Architecture | `/architecture` | `docs/architecture.md` |
| 3 | Design review | `/design-review` | `docs/design-review.md` |
| 4 | Planning | `/implementation-plan` | `docs/impl-plan.md` |
| 5 | Implementation | `/implement` | code and tests, `docs/verification.md` |
| 6 | Review | `/review-verify` | `docs/code-review.md` |
| 7 | Verify | `/review-verify` | `docs/verification.md` |
| 8 | Pull request | `/pr-description` | `docs/pr-description.md`, `CHANGELOG.md` |

Steps 6 and 7 share one command, as in the `CLAUDE.md` table ("6-7 Review & verify"). Full guide: `docs/SDLC-GUIDE.md`.
