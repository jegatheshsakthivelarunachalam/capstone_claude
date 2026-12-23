# Pull Request Description

## Summary

Closes the gaps found in design review for API Documentation Sync: the JSON
report now carries baseline and candidate change detail and a bounded
`patch_status` instead of a stale temp path, and the existing rule that a missing
(`Not Found`) fact fails the check is now a documented requirement (FR-37) with
tests. The suggested patch now diffs the PR's `docs/api.md`
against the live API, and the protected reporter posts per-category counts only
and links the patch only when it was published. The Technical Profile Generator
is unchanged and gains tests only.

## Changes Made

- **Report contract (`src/api_doc_sync/cli.py`):** add `baseline_changes`
  (baseline added/removed/modified detail) next to the existing `changes`
  (candidate detail); replace `patch_path` with `patch_status`
  (`published` / `withheld_unsafe` / `not_applicable`). **Breaking for anything
  reading `patch_path`** from the JSON report.
- **Patch base (`cli.py`):** the suggested patch is the diff from the PR's
  `docs/api.md` to the generated documentation (full generated text if the PR has
  no `docs/api.md`). The patch text is computed once in `run()` and written by
  `main()`.
- **Missing facts (FR-37):** behavior unchanged (already exit 1); now specified
  and tested.
- **Missing baseline:** `main()` prints `Committed docs/api.md baseline is missing.`
  to stderr; the exit code is still 1.
- **`src/api_doc_sync/github_report.py`:** add `classify_patch()` to derive the
  patch status.
- **Reporter (`.github/workflows/api-doc-sync-report.yml`):** validate the new
  keys, `patch_status` values and change categories; show added/removed/modified
  **counts** for baseline and candidate (no names); link the patch only when
  `published`; say so when it was withheld; reject the old `patch_path` key.
- **Cleanup:** remove an unused temporary-directory block in `cli.run`.
- **Tests (+48 since the 176-test baseline):** missing-facts blocking, report
  detail, patch status and patch base, missing-baseline message, drift detail for
  removed/modified categories, JSON report redaction, no secrets/OIDC and no
  commit/push in the workflows, and Technical Profile CLI error paths. A new
  Node-driven test runs the reporter's real script against mocked GitHub objects
  (`test_reporter_script.py`, `reporter_harness.js`; skipped if `node` is absent).
- **Docs:** requirements §13–15 (FR-27 to FR-39, TP baseline), architecture
  addendum A1–A10, design review addendum, implementation plan, code review, and
  verification record, each with the decisions and open questions.
- **Not changed:** `src/doc_sync_capstone/` (hash-verified), `api-doc-sync.yml`,
  `fetch_artifact.py`, dependencies.

## Test Evidence

Run locally on Windows, Python 3.14.0, Node v24.15.0. Full record in
`docs/verification.md` (sections E, H, I, J).

- `python -m unittest discover -s tests -v` — `Ran 224 tests in 5.240s` … `OK`
  (176 before this work).
- `python -m unittest discover -s tests/integration -v` — `Ran 7 tests` … `OK`.
- `python -m compileall -q src tests` — exit 0.
- PyYAML `safe_load` of `api-doc-sync.yml`, `api-doc-sync-report.yml`,
  `tests.yml`, `doc-sync.yml` — `YAML valid`.
- `sha256sum src/doc_sync_capstone/*.py` compared with the pre-change hashes —
  identical.
- Reporter script run under Node against 11 mock reports; a manual mutation of
  the patch-link condition made 2 tests fail, and restoring it made them pass.
- Generated Markdown from an OpenAPI 3.1 document seeded with a token,
  `token=`, `Bearer`, `password:` values and an external `$ref`: `Not Found`
  rendered for missing facts, no seeded secret or external host in the Markdown
  or its decoded metadata block.
- **Hosted GitHub Actions (PR #1, head `e0d1f31`):**
  - Tests: `unit-tests (3.10)` and `unit-tests (3.14)` **pass**, `Ran 224 tests` …
    `OK` on both ([run 51284985094](https://github.com/jegatheshsakthivelarunachalam/capstone_claude/actions/runs/51284985094)).
  - API Documentation Sync: **pass** — no baseline or candidate drift, no missing
    facts, `patch_status: not_applicable`
    ([run 51284985095](https://github.com/jegatheshsakthivelarunachalam/capstone_claude/actions/runs/51284985095)).
  - Reporter: **success**; the existing bot comment was updated in place to
    "up to date", counts only ([run 51285131140](https://github.com/jegatheshsakthivelarunachalam/capstone_claude/actions/runs/51285131140)).
  - Earlier, with the demo drift config, the sync check failed with exit 1 as
    intended and the reporter posted the drift counts and patch link
    ([run 51284474614](https://github.com/jegatheshsakthivelarunachalam/capstone_claude/actions/runs/51284474614),
    [run 51284616010](https://github.com/jegatheshsakthivelarunachalam/capstone_claude/actions/runs/51284616010)).
  - Details in `docs/verification.md` sections K to M.

## Known Limitations

- **Large diff by construction:** this repository has no earlier history. `main`
  holds a stub README and `.gitignore` plus the sync engine, packaging files, the
  protected reporter, the protected config (no-drift mock app) and the
  `docs/api.md` baseline, which the PR workflow needs on the default branch. The
  PR diff therefore shows the rest of the project as added. "Changes Made"
  describes the changes relative to the ported Copilot-era baseline, not
  relative to `main`.
- **Not verified:** a live Technical Profile run against GitHub; a dependency
  vulnerability audit (`pip_audit` not installed, nothing installed); branch
  protection requiring the API Documentation Sync check (repository settings
  were not changed). The hosted `Tests`, sync, and reporter runs are now verified
  (see Test Evidence). The hosted `withheld_unsafe` patch path was exercised only
  in unit and Node tests.
- A stale base with PR docs that already match the live API still fails the
  check (baseline drift) but produces no patch, because nothing is left to apply.
- Credentialed fetching stays disabled in CI (no secrets or OIDC in the build
  job); credential isolation for PR-controlled code is unresolved (DR-08).
- The PR-visible build workflow is not a fully trusted boundary; require the
  check and maintainer review of workflow changes.
- No test inspects `startup_command` content for secrets (AC-S5 covered only
  indirectly). No explicit message exists for a missing PR `docs/api.md`.
- The reporter validates change categories and counts, not item types inside
  the lists (never rendered; 10 MB cap).
- Open decisions: `.claude/hooks` and `settings.json` referenced by `CLAUDE.md`
  do not exist (OQ-5); `fetch_artifact.py` appears unused (OQ-6); artifact
  filename `api-doc-sync-report.json` vs the architecture's
  `api-doc-sync-summary.json` (OQ-7). Patient API 4xx/5xx and business rules
  remain `Not Found`.
- The project is not a git repository here, so this description was written from
  the session's change record and file timestamps, not from `git diff`.

## Reviewer Checklist

- [ ] Confirm FR-27 to FR-39 and TP-* in `docs/requirements.md` §13–15 match the
  behavior.
- [ ] Check that anything consuming the JSON report no longer expects
  `patch_path` (now `patch_status`).
- [ ] Review the reporter script changes in `api-doc-sync-report.yml`: key
  allow-list, category validation, counts-only comment, patch link condition.
- [ ] Confirm the patch base (PR docs → live API) is the behavior you want.
- [ ] Confirm missing facts blocking the check (FR-37) is acceptable.
- [ ] Verify missing facts render as `Not Found` and secrets are redacted in the
  generated Markdown.
- [ ] Run `python -m unittest discover -s tests -v` (and on Python 3.10).
- [ ] Confirm `src/doc_sync_capstone/` is unchanged.
- [ ] Review the hosted run results linked under Test Evidence (done on this
  PR; re-check after further pushes).
- [ ] Confirm that `.github/doc-sync.yml` on `main` (no demo drift) and the
  `docs/api.md` baseline are what you want as the protected baseline.
- [ ] Decide OQ-5, OQ-6 and OQ-7, or accept them as follow-ups.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
