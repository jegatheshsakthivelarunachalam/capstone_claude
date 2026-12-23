# Code Review

## Review of the 2026-12-23 implementation (tasks T1–T8)

- **Scope:** `src/api_doc_sync/cli.py`, `src/api_doc_sync/github_report.py`,
  `.github/workflows/api-doc-sync-report.yml`, and the new/changed tests
  (`test_cli.py`, `test_report.py`, `test_drift.py`, `test_workflow.py`,
  `test_reporter_script.py`, `reporter_harness.js`, `tests/test_profile.py`),
  against [requirements.md](./requirements.md) §13–15 (FR-27 to FR-39, TP-*).
- **Method:** code reading plus the checks in `docs/verification.md` §H.
  No git history exists, so the review is of the files as they now stand, not of a diff.
- **Result:** **No blocking defects in the implemented changes.** (Update 2026-12-23: CR-8 and CR-9/OQ-5 closed; CR-10 to CR-12 added.) The one Medium
  issue (CR-1) was fixed on 2026-12-23 after the review, at the user's direction.
  CR-2 to CR-4 were fixed afterwards. CR-5 to CR-9 (Low/Info) remain **unresolved**.

## Findings

| ID | Severity | Status | Finding |
|---|---|---|---|
| CR-1 | Medium | **Resolved 2026-12-23** | Patch base. When only the PR's `docs/api.md` was wrong the patch (baseline → live) was empty, so `patch_status` was `not_applicable` and the author had no patch (reproduced: `candidate_has_drift: True, patch_status: not_applicable, exit 1`). **Fix (user decision):** the patch is now the diff from the PR's `docs/api.md` to the generated documentation; if the PR has no `docs/api.md`, it is the full generated text. `run()` computes `patch_text` once and `main()` writes it. The same scenario now gives `patch_status: published`. Regression tests: `test_patch_diffs_pr_docs_against_live_api_when_only_pr_docs_drift`, `test_no_patch_when_pr_docs_already_match_live_api`, `test_patch_is_full_generated_text_when_pr_docs_missing`, `test_missing_baseline_still_diffs_pr_docs`. **Behavior to note:** a stale base with PR docs that already match the live API still fails the check (baseline drift) but yields no patch, because there is nothing left to apply. |
| CR-2 | Low | **Resolved 2026-12-23** | The unused `tempfile.TemporaryDirectory` block in `cli.run` was removed (body un-indented, `import tempfile` dropped). No behavior change; the full suite passes. |
| CR-3 | Low | **Resolved 2026-12-23** | The reporter now reads `report.changes` directly, and the `assertNotIn("report.changes")` text assertion that forced the workaround was removed. The "no names in the comment" behavior is covered by the Node-driven tests (`test_comment_never_contains_names_from_the_report`). |
| CR-4 | Low | **Resolved 2026-12-23** | `reporter_harness.js` now locates the single `actions/github-script` step and the `script: |` after it, and throws if there is not exactly one such step. New test `test_harness_refuses_ambiguous_script_steps`; also checked by hand with zero and two steps. |
| CR-5 | Low | Open (accepted by design) | The reporter validates change categories and counts but not the item types inside each list. Items are never rendered, and the report is capped at 10 MB, so there is no output risk; it is a validation looseness only. |
| CR-6 | Info | Open | `main()` prints an explicit message for a missing baseline (FR-31/AC-S3) but not for a missing PR candidate document (`candidate_missing`); the reporter still titles it "PR API documentation missing". Not required by the approved text. |
| CR-7 | Info | Open | AC-S5 (no secret in `startup_command`/argv) is covered only indirectly: the build workflow has no `secrets.`/`id-token`, and the lifecycle strips secret-shaped environment variables. No test inspects `startup_command` content. |
| CR-8 | Info | **Resolved 2026-12-23** | Dependency vulnerability check run (see `docs/verification.md` section N). `pip_audit` is still not installed and was not installed; the public OSV database was queried for exact name/version pairs instead. **Runtime dependency `PyYAML` 6.0.5 (installed) and 6.0.2 (declared floor): 0 advisories.** Two other results are recorded as CR-10 and CR-11. |
| CR-9 | Info | **OQ-5 resolved 2026-12-23** | OQ-5 (missing `.claude/hooks`, `settings.json`): `.claude/settings.json` plus `guard_bash.py`, `guard_write.py`, `run_tests.py` and the shared `hook_common.py` were added, with 69 tests in `tests/test_hooks.py`. OQ-6 (unused `fetch_artifact.py`) and OQ-7 (artifact filename) remain open and undecided. |
| CR-10 | Low | Open | `pyproject.toml` declares `requires = ["setuptools>=69", "wheel"]`. The floor `setuptools 69.0.0` has **7 OSV advisory IDs** (4 distinct: GHSA-5rjg-fvgr-3xxf, GHSA-cx63-2mw6-8hw5, GHSA-h35f-9h28-mq5c, GHSA-xmj3-9gf7-h52w; highest fixed version listed 84.1.0). Build isolation normally installs the newest setuptools, so the exposure is the allowed floor, not an observed install. Not changed: raising the floor needs a check that it supports Python 3.10 (the CI matrix). `wheel` has no floor and was not queried. |
| CR-11 | Info | Open | The project virtualenv has `pip 25.2` with **12 OSV advisory IDs** (6 distinct GHSA, each with a PYSEC alias; highest fixed version listed 26.2.0). pip is a tool in the local environment, not a declared project dependency. Not changed: upgrading the local environment was not requested. |
| CR-12 | Info | Open | The guard hooks are a best-effort convenience, not a security boundary: they inspect command and write text and can be bypassed by indirection they cannot see. As documented in `docs/SDLC-GUIDE.md` they **deny** `git push`, so a push must be run by the user (`! git push ...`). Credential-shaped content in `tests/` is an *ask*, not a denial, because the suite seeds fake secrets. The `git push` deny was observed firing in the live session that created the hooks (see `docs/verification.md` section N); the other hook paths were verified by tests only. |

## Checklist

| Area | Result | Evidence |
|---|---|---|
| Correctness | Pass (CR-1 fixed) | `has_drift = baseline OR candidate`, missing facts and missing baseline exit 1, `patch_status` consistent between `run()` and `main()` (shared `build_patch_text`). Reporter ran under Node against 11 cases. CR-1 was a semantic gap, not a crash. |
| Security | Pass with limitations | Generated API Markdown: seeded GitHub-token, `token=`, `Bearer`, `password:` values and an external `$ref` host were all absent from the Markdown and from the decoded embedded metadata. Technical Profile render: token, bearer, `api_key=` values redacted and `<script>` escaped. Reporter comment contains counts only (test seeds `/private-path-name`, `Patient`, `email`; none appear). Pattern-based redaction cannot catch every arbitrary secret. No secrets/OIDC in the build workflow. |
| Error handling | Pass | Missing baseline (message + exit 1), unsafe patch (`withheld_unsafe`, no file), reporter rejects legacy key, unknown status, unknown category, inconsistent aggregate, missing report. Profile: HTTP/parse errors and write failure exit nonzero, no output file. |
| Tests | Pass with gaps | 220 tests pass; every new or changed function has a direct test (`build_patch_text`, `classify_patch`, `main` branches, reporter script). A manual mutation was caught. Gaps: CR-7; hosted run not verified; Python 3.10 not run. |
| Clarity | Pass (CR-2, CR-3 fixed) | Small, readable changes. |
| Duplication | Pass | Patch text logic consolidated into one helper; the JS count helper is defined once. |
| Dependency safety | Pass with CR-8 | No new runtime dependency. Node is used only by an optional test (skipped if absent) and runs the repository's own workflow script with mocked objects and no network access. Vulnerability audit not run. |

## Generated Markdown validation (missing facts and redaction)

Run on 2026-12-23 against an OpenAPI 3.1 document seeded with secrets and an
external `$ref` (details in `docs/verification.md` §H):

- Missing operation summary, parameters, request body, response description and
  headers render as `Not Found`; the unresolved external `$ref` is reported as a
  missing fact (`GET /patients response 404 … unresolved schema`) and no request
  was made to its host.
- Secret-like values render as `[REDACTED]` in summary, response description and
  schema property descriptions.
- Output is written as UTF-8.

## Earlier Technical Profile review (historical)

The 2026-12-07 review below covered only the Technical Profile Generator. Its
conclusions still hold for `src/doc_sync_capstone/` (hash-verified unchanged),
but its test count is out of date: `tests/test_profile.py` now has 31 tests
(26 before this run).

## Review result

**No blocking findings** against the approved scope in
[requirements.md](./requirements.md).

## Checklist

| Area | Result | Evidence |
|---|---|---|
| Correctness | Pass | Collects repository metadata, languages, README, and supported manifests; missing values render as `Not Found`. |
| Security | Pass with limitation | Does not execute repository code or echo response bodies; validates HTTPS GitHub URLs, rejects DTD/entity declarations, escapes rendered Markdown/HTML, and redacts common credential/token patterns. |
| Error handling | Pass | API, malformed JSON/XML, truncated tree, oversized files, unsupported encoding, and write failures return explicit errors/nonzero status. |
| Test coverage | Pass | 26 standard-library unit tests cover public functions, missing facts, malformed data, error responses, overwrite behavior, and redaction. |
| Code clarity | Pass | A small standard-library implementation separates extraction, API access, CLI, and rendering behavior. |
| DRY principle | Pass | No material duplicated logic identified in the implemented scope. |
| Dependency safety | Pass | No third-party runtime or test packages are required; there are no dependency manifests to audit. |

## Limitations

- Secret filtering recognizes common token and credential patterns; no
  pattern-based detector can identify every possible arbitrary secret string.
  Avoid placing credentials in repository descriptions, README prose, or
  manifest metadata.
- Anonymous GitHub API requests are subject to GitHub's rate limits.
- Only public repositories and the three documented manifest types are
  supported. Confluence publishing is not implemented.

## Follow-up

No code changes were required by this review. A human reviewer should confirm
the secret-filtering limitation is acceptable before approving external use.
