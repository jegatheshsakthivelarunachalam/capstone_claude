# Verification Evidence

## Implementation run — 2026-12-23 (tasks T0–T8 of `docs/impl-plan.md`)

Environment: Windows 11, Python 3.14.0, Node.js v24.15.0. The project is not a
git repository, so no git-based check was run.

### A. Baseline before changes (T0)

| Command | Result |
|---|---|
| `python -m unittest discover -s tests` | `Ran 176 tests` … `OK` |
| `sha256sum src/doc_sync_capstone/*.py` | recorded (below) |

```
1d0ff458…f22f  src/doc_sync_capstone/__init__.py
b4791e3d…ac501 src/doc_sync_capstone/__main__.py
4bebe061…0534  src/doc_sync_capstone/profile.py
```

### B. Changes made

| Task | Change | Files |
|---|---|---|
| T1 (FR-37) | Tests only; behavior already existed | `tests/test_api_doc_sync/test_cli.py` |
| T2 (AC-S3) | `main()` prints `Committed docs/api.md baseline is missing.` to stderr when the report says the baseline is missing; exit code stays 1 | `src/api_doc_sync/cli.py` |
| T3 (FR-38, OQ-8) | Report gains `baseline_changes`; `changes` kept as candidate detail | `src/api_doc_sync/cli.py` |
| T4 (FR-39) | `patch_path` replaced by `patch_status` (`published` / `withheld_unsafe` / `not_applicable`); new `classify_patch()`; shared `build_patch_text()` so `run()` and `main()` use the same patch text; unused temp patch file and `temp` variable removed | `src/api_doc_sync/github_report.py`, `src/api_doc_sync/cli.py` |
| T5 | Reporter: new allowed keys, `patch_status` and category validation, per-category counts for both comparisons, patch link only when `published`, withheld/not-applicable line, no count lines for an invalid or missing report | `.github/workflows/api-doc-sync-report.yml` |
| T6 | Gap tests (see C) | `test_drift.py`, `test_report.py`, `test_workflow.py`, `test_reporter_script.py` (new), `reporter_harness.js` (new) |
| T7 | Technical Profile tests only | `tests/test_profile.py` |

Not changed: `src/doc_sync_capstone/` (hash-verified, see E), `.github/workflows/api-doc-sync.yml`,
`requirements.md`/`architecture.md` (beyond the already-approved edits), `fetch_artifact.py`.

### C. Requirement → test traceability (T6, T7)

"New" = added in this run. Existing tests were found by reading test names and
bodies, not by mutation testing.

| Requirement | Tests |
|---|---|
| FR-27 semantic comparison | `test_drift`: `test_unchanged_markdown_has_no_drift`, `test_operation_change_is_drift`, `test_tag_changes_are_semantic_drift` |
| FR-28 added/removed/modified | `test_drift`: `test_added_operation_is_reported_in_detail`, `test_added_schema_and_fields_are_reported`, `test_removed_schema_field_is_reported`; **new:** `test_removed_path_operation_and_schema_are_reported`, `test_modified_path_and_operation_are_reported`, `test_modified_schema_and_field_are_reported`, `test_identical_models_report_no_changes_in_any_category` |
| FR-29 JSON report | **new:** `test_cli.MissingFactsAndReportTests.test_report_contains_baseline_and_candidate_changes`, `test_report_changes_are_empty_without_documents`, `test_report_contains_no_temp_path`; **new:** `test_report.test_report_json_redacts_secret_like_values`; existing: `test_report_write_failure_is_artifact_error` |
| FR-30 patch | existing `test_report` patch tests; **new:** `test_cli.MainOutputTests.test_patch_option_writes_safe_patch_file`, `test_patch_option_withholds_unsafe_patch`, `BuildPatchTextTests` (3) |
| FR-31 missing/invalid baseline | existing `test_drift.test_missing_baseline_is_explicit_failure`, `test_invalid_baseline_metadata_is_explicit_failure`, `test_cli.test_missing_baseline_returns_failure_and_candidate`; **new:** `MainOutputTests.test_missing_baseline_prints_explicit_message`, `test_present_baseline_prints_no_missing_message` |
| FR-32 no commit/push | existing assertions in `test_workflow`; **new:** `test_workflows_never_commit_or_push` |
| FR-33 limits | existing: `test_openapi_fetch.test_rejects_content_over_ten_mb`, `test_openapi_extract.test_rejects_more_than_500_paths`, `…500_schemas`, `test_local_ref_resolves_to_depth`, `test_markdown.test_markdown_line_limit_is_enforced`, `…byte_limit_is_enforced`; fetch retry/timeout: `test_retries_four_total_attempts`. Not audited: 5-minute startup deadline beyond `test_readiness_timeout_enforces_deadline` |
| FR-34 untrusted input / not a trusted boundary | existing `test_workflow` (`pull_request`, no `pull_request_target`, read-only); README limitation text is documentation, not a test |
| FR-35 least privilege | existing `test_workflow` permission assertions |
| FR-36 secret sourcing | existing `test_lifecycle.test_environment_excludes_secret_shaped_values`, `test_config.test_rejects_actual_credentials_in_secret_name_mapping`; **new:** `test_workflow.test_build_workflow_receives_no_secrets_or_oidc`. **Gap (Not Found):** no test asserts that `startup_command` text is free of secrets (AC-S5 only partly covered); adding such a check would be new behavior and is not in the approved plan |
| FR-37 missing facts block | **new:** `test_missing_fact_without_drift_fails_the_check`, `test_no_missing_fact_and_no_drift_passes` |
| FR-38 report detail / counts only | **new:** the `baseline_changes`/`changes` tests above; `test_reporter_script`: `test_comment_shows_category_counts_for_both_comparisons`, `test_comment_never_contains_names_from_the_report`, `test_unknown_change_category_is_rejected` |
| FR-39 patch status | **new:** `test_cli` `test_report_replaces_patch_path_with_patch_status`, `test_patch_status_not_applicable_when_nothing_changes`, `test_patch_status_withheld_for_unsafe_patch`, `test_missing_baseline_patch_status_uses_candidate_text`; `test_report` `classify_patch` tests (5); `test_reporter_script` `test_published_patch_is_linked`, `test_withheld_patch_is_explained_and_not_linked`, `test_not_applicable_patch_is_not_linked`, `test_legacy_patch_path_key_is_rejected`, `test_unknown_patch_status_is_rejected` |
| Reporter aggregate rule | **new:** `test_inconsistent_aggregate_drift_is_rejected`; existing text assertions in `test_workflow` |
| TP-AC-01 sections | existing `test_collects_repository_facts_and_missing_files`, `test_renders_missing_values_and_redacts_secrets`, `MainTests.test_generates_output_file` |
| TP-AC-02 `Not Found` | existing `test_collects_repository_facts_and_missing_files`, `test_handles_empty_repository_without_default_branch` |
| TP-AC-03 invalid URL | existing `test_reports_invalid_url_as_cli_error`; **new:** `test_invalid_url_makes_no_network_request` |
| TP-AC-04 overwrite guard | existing `test_refuses_to_overwrite_existing_file_without_force`, `test_force_replaces_existing_file` |
| TP-AC-05 secrets redacted | existing `test_redacts_common_tokens_and_credentials`, `test_summarizes_first_paragraph_and_redacts_secrets`, `test_renders_missing_values_and_redacts_secrets` |
| TP-AC-06 failure, no output | existing `test_fails_on_truncated_repository_tree`, `test_reports_http_error_without_echoing_response_body`, `test_rejects_oversized_content`, `test_reports_missing_package_fields_and_invalid_json`; **new:** `test_repository_error_exits_nonzero_and_writes_no_file`, `test_malformed_manifest_error_exits_nonzero_and_writes_no_file` |
| TP-FR-09 default path | **new:** `test_default_output_path_is_technical_profile_md` |
| TP-FR-13 write failure | **new:** `test_output_write_failure_exits_nonzero_with_safe_message` |
| TP-AC-07 no execution / no Confluence | no runtime test; the module imports no subprocess or Confluence client (code reading only; not a test) |

### D. Smaller test runs (each executed)

| Command | Result |
|---|---|
| `python -m unittest tests.test_api_doc_sync.test_cli tests.test_api_doc_sync.test_report` | 44 tests, OK |
| `python -m unittest tests.test_api_doc_sync.test_reporter_script tests.test_api_doc_sync.test_workflow` | 14 tests, OK (before adding two workflow tests) |
| `python -m unittest tests.test_api_doc_sync.test_drift tests.test_api_doc_sync.test_report tests.test_api_doc_sync.test_workflow` | 37 tests, OK |
| `python -m unittest tests.test_profile` | 31 tests, OK |

Mutation check (manual): the reporter link condition was temporarily changed to
link any existing artifact; `test_reporter_script` then reported 2 failures
(`test_not_applicable_patch_is_not_linked`, `test_withheld_patch_is_explained_and_not_linked`).
The file was restored and the tests passed again.

### E. Final checks (T8)

| Command | Result |
|---|---|
| `python -m unittest discover -s tests -v` | `Ran 220 tests in 7.431s` … `OK`, exit 0 (176 before + 44 new) |
| `python -m compileall -q src tests` | exit 0 |
| PyYAML `safe_load` of `api-doc-sync.yml`, `api-doc-sync-report.yml`, `tests.yml`, `doc-sync.yml` | `YAML valid` |
| `sha256sum src/doc_sync_capstone/*.py` compared with section A | identical → `src/doc_sync_capstone/` **unchanged** |

`tests/test_profile.py` changed (tests only): sha256 `4e31eca0…cccf`.

### F. Not verified

- **Hosted GitHub Actions run** of either workflow, including the modified
  reporter. The reporter script was run only locally in Node with mocked
  `github`/`core`/`context` objects (`test_reporter_script.py`); real artifact
  download, comment create/update, and permissions are **NOT VERIFIED**.
- **Python 3.10** (the `tests.yml` matrix also runs 3.10): not available here;
  only 3.14.0 was run.
- `test_reporter_script.py` skips when `node` is absent; in this run it ran.
- Live mock-application drift demonstration (older section 5 below) was **not**
  re-run in this pass.
- `git diff --check` and `git status`: not applicable (not a git repository).
- No commit, push, or pull request was made.

### G. Remaining open items (unchanged by this run)

OQ-5 (hooks / `settings.json`), OQ-6 (`fetch_artifact.py`), OQ-7 (artifact
filename), OQ-1, OQ-3, OQ-4. `docs/architecture.md` §A5 describes the missing-baseline
message as a target; it is now implemented.

### H. Review and verify run (`/review-verify`, 2026-12-23)

Nothing in `src/`, `tests/`, or `.github/` was changed during this run.

| Command / action | Actual result |
|---|---|
| `python -m unittest discover -s tests -v` | `Ran 220 tests in 5.094s` … `OK`, exit 0 |
| `python -m unittest discover -s tests/integration -v` | `Ran 7 tests` … `OK` |
| `python -m compileall -q src tests` | exit 0 |
| PyYAML `safe_load` of `api-doc-sync.yml`, `api-doc-sync-report.yml`, `tests.yml`, `doc-sync.yml` | `YAML valid` |
| `sha256sum src/doc_sync_capstone/*.py` vs the section A hashes | identical (unchanged) |
| `python -m pip show pyyaml` | `6.0.5` (declared `>=6.0.2,<7.0.0`) |
| `python -m pip_audit` | **Not run** — module not installed; nothing was installed |

**Generated API Markdown validation** (ad-hoc script in the session scratchpad,
not part of the repository). Input: an OpenAPI 3.1 document with a GitHub-style
token in an operation summary, `token=…` in `info.description`, `Bearer …` in a
response description, `password: …` in a schema property description, a response
with no description, and a `404` schema using `$ref: https://evil.example/s.json`.

- `Not Found` present for the missing summary, parameters, request body, response
  description and headers.
- `missing_facts` listed `GET /health response 200: description` and
  `GET /patients response 404 media type application/json: unresolved schema`.
- The seeded token, `supersecretvalue…`, bearer value, password value and the
  external host were **absent** from the Markdown and from the base64 metadata
  block after decoding it (all five checks `False`).
- Secret-like text appeared as `[REDACTED]`.

**Technical Profile rendering** (offline, a hand-built `TechnicalProfile`): token,
bearer and `api_key=` values absent from the output; `<script>` appeared escaped
as `&lt;script&gt;`. No live GitHub API call was made in this run.

**Candidate-only drift case** (ad-hoc, mocked): `has_drift: True,
baseline_has_drift: False, candidate_has_drift: True, patch_status:
'not_applicable', exit code 1` — evidence for finding CR-1 in
`docs/code-review.md`.

**Still not verified:** hosted GitHub Actions run of either workflow; Python 3.10;
live Technical Profile run against GitHub; live mock-application drift demo;
dependency vulnerability audit; `git`-based checks (not a git repository).

**Open findings after this run:** CR-1 (Medium, needs a decision), CR-2 to CR-9
(Low/Info). See `docs/code-review.md`. *CR-1 was subsequently fixed; see section I.*

### I. CR-1 fix — patch base is the PR's `docs/api.md` (2026-12-23)

Decision (user): diff the PR docs against the live API.

Changed: `src/api_doc_sync/cli.py` (`CliResult.patch_text`, `build_patch_text`
now takes the PR's documentation, `run()` computes the patch once, `main()`
writes `result.patch_text`) and `tests/test_api_doc_sync/test_cli.py`
(3 tests updated for the new field/semantics, 4 regression tests added, 1 test
replaced). No other source, workflow, or Technical Profile file changed.

| Command / action | Actual result |
|---|---|
| Ad-hoc candidate-only drift reproduction (same script as section H) | before: `patch_status: 'not_applicable'`; after: `patch_status: 'published'` |
| `python -m unittest tests.test_api_doc_sync.test_cli` | first run after the code change: 3 failures (tests that encoded the old base); after updating them: `Ran 31 tests` … `OK` |
| `python -m unittest discover -s tests -v` | `Ran 223 tests in 5.121s` … `OK`, exit 0 |
| `python -m unittest discover -s tests/integration -v` | `Ran 7 tests` … `OK` |
| `python -m compileall -q src tests` | exit 0 |
| PyYAML `safe_load` of the four workflow/config files | `YAML valid` |
| `sha256sum src/doc_sync_capstone/*.py` vs section A | identical (unchanged) |

Not re-verified in this step: hosted GitHub Actions run, Python 3.10, live
GitHub profile run, dependency audit (unchanged from section H).

### J. CR-2 to CR-4 fixes (2026-12-23)

Changed: `src/api_doc_sync/cli.py` (unused temp directory block and `import
tempfile` removed), `.github/workflows/api-doc-sync-report.yml`
(`report["changes"]` → `report.changes`), `tests/test_api_doc_sync/test_workflow.py`
(one text assertion removed), `tests/test_api_doc_sync/reporter_harness.js`
(explicit single-step lookup), `tests/test_api_doc_sync/test_reporter_script.py`
(one test added).

| Command / action | Actual result |
|---|---|
| `python -m unittest discover -s tests -v` | `Ran 224 tests in 5.240s` … `OK`, exit 0 |
| `python -m unittest discover -s tests/integration -v` | `Ran 7 tests` … `OK` |
| `python -m compileall -q src tests` | exit 0 |
| PyYAML `safe_load` of the four workflow/config files | `YAML valid` |
| `sha256sum src/doc_sync_capstone/*.py` vs section A | identical (unchanged) |
| Harness run by hand on a workflow copy with two `actions/github-script` steps, and on one with none | both exit with `expected exactly one github-script step, found N` |
| Candidate-only drift reproduction (section H script) | still `patch_status: 'published'` |

Not re-verified: hosted GitHub Actions run, Python 3.10, live GitHub profile run,
dependency audit.

### K. Hosted GitHub Actions results (PR #1, checked 2026-12-23)

Repository `jegatheshsakthivelarunachalam/capstone_claude`, pull request #1,
head `feature/api-doc-sync-review-fixes`, base `main` (stub). Retrieved with
`gh run list`, `gh pr checks 1`, `gh run view`, and the job logs.

| Workflow | Event | Result |
|---|---|---|
| Tests / unit-tests (3.10) | pull_request, push | **pass** — `Ran 224 tests in 5.490s`, `OK` (PR run) |
| Tests / unit-tests (3.14) | pull_request, push | **pass** — `Ran 224 tests in 3.456s`, `OK` (PR run) |
| API Documentation Sync | pull_request | **failed** at step 6 "Install protected dependencies and engine"; step 7 (fetch and analyze) skipped |
| API Documentation Sync Reporter | workflow_run | **did not run** |

Cause of the sync failure (from the log): the workflow checks out the sync engine
from the default branch, which is the stub `main`, so
`Could not open requirements file: 'requirements.txt'` and `neither 'setup.py'
nor 'pyproject.toml' found`. This is a bootstrap consequence of the stub-`main`
structure, not a code or test failure. The reporter lives only on the feature
branch and `workflow_run` runs from the default branch, so it could not trigger.

The Node-driven reporter tests ran and passed on both Python versions. This
closes the earlier "Python 3.10 not verified" item.

**Still not verified:** hosted execution of the sync CLI against a live
application, the drift check, artifact upload, and the protected reporter
(comment create/update and permissions). These need the engine and reporter on
`main` (see the options posted on the PR).

### L. Hosted end-to-end run after the engine was placed on `main` (2026-12-23)

`main` commit `73127c3` added `src/api_doc_sync/`, `pyproject.toml`,
`requirements.txt`, `.github/workflows/api-doc-sync-report.yml`,
`.github/doc-sync.yml` and `docs/api.md` (identical to the feature branch). The
feature branch merged `main` cleanly (`439e23c`), which started new runs.
Retrieved with `gh run list/view`, the failed-step log, the artifacts API and the
issue-comments API.

| Workflow | Run | Result |
|---|---|---|
| Tests (3.10, 3.14; push and pull_request) | 51284459987, 51284474428 | pass |
| API Documentation Sync | 51284474614 | steps 1–6 and 8 pass; step 7 "Fetch and analyze" **exit 1** |
| API Documentation Sync Reporter | 51284616010 | success (download report, create/update comment) |

Step 7 output (sanitized report): `baseline_has_drift: true`,
`candidate_has_drift: true`, `has_drift: true`, `missing_facts: []`,
`patch_status: "published"`, added path `/appointments`, added operation
`GET /appointments` in both `baseline_changes` and `changes`. The failure is the
intended drift from `--demo-drift` in `.github/doc-sync.yml`
(`tests/integration/mock_app.py` adds `/appointments`; `docs/api.md` has none).

Artifact `api-doc-sync-report`: 1809 B, expires 2026-12-28 (5 days).

Reporter comment posted on PR #1: counts only for baseline and candidate, no
path/schema names, `Patch: available`, workflow-run and patch links.

This closes the "hosted reporter not verified" item from sections F and K.

**Still not verified:** a hosted run with no drift (passing check); branch
protection requiring the check; a hosted run of the Technical Profile generator
against GitHub.

### M. No-drift configuration and passing hosted run (2026-12-23)

`main` commit `5fec7fe` dropped `--demo-drift` from the startup command in
`.github/doc-sync.yml` (only that line changed). The feature branch merged `main`
(head `e0d1f31`), starting new runs.

| Workflow | Run | Result |
|---|---|---|
| Tests (3.10, 3.14; push) | 51284976024 | pass |
| Tests (3.10, 3.14; pull_request) | 51284985094 | pass |
| API Documentation Sync | 51284985095 | **success** — steps 1–8 pass |
| API Documentation Sync Reporter | 51285131140 | **success** |

Sanitized report from the sync run: `baseline_has_drift: false`,
`candidate_has_drift: false`, `has_drift: false`, `missing_facts: []`,
`patch_status: "not_applicable"`, `path_count: 2`, `schema_count: 1`, all twelve
change categories empty. Artifact `api-doc-sync-report` 488 B.

The existing bot comment (id 7985167400) was **updated in place**, not
duplicated: title "PR API documentation is up to date", counts only, `Patch: not
applicable`, workflow-run link, no patch link.

Together with sections K and L this verifies on a hosted runner: install, mock-app
startup, fetch, drift detection (both a drift case and a no-drift case), artifact
upload, and the protected reporter's create/update behavior.

**Still not verified:** hosted `withheld_unsafe` patch behavior (covered by unit
and Node tests only); branch protection requiring the check (settings unchanged);
a hosted run of the Technical Profile generator against GitHub; dependency
vulnerability audit (`pip_audit` not installed).

### N. Guard hooks (OQ-5) and dependency vulnerability check (2026-12-23)

Branch `feature/capstone-rubric-gaps`, created from `main` (`18ff7d2`).

**Hooks added (OQ-5 / DR-14):** `.claude/settings.json`, `.claude/hooks/hook_common.py`,
`guard_bash.py`, `guard_write.py`, `run_tests.py`; tests in `tests/test_hooks.py`.

| Command / action | Actual result |
|---|---|
| `python -m unittest tests.test_hooks` | `Ran 69 tests` … `OK` |
| `python -m unittest discover -s tests -v` | `Ran 293 tests in 11.264s` … `OK`, exit 0 (224 before + 69 new) |
| `python -m unittest discover -s tests/integration -v` | `Ran 7 tests` … `OK` |
| `python -m compileall -q src tests .claude/hooks` | exit 0 |
| PyYAML `safe_load` of the four workflow/config files; `json.load` of `.claude/settings.json` | `YAML and settings.json valid` |
| `git diff --stat main -- src/doc_sync_capstone` | empty — Technical Profile generator unchanged |
| Manual smoke through real subprocesses (stdin JSON) | `git push origin x` → deny; `git commit -m "push it"` → ask; `ls -la` → allow; `echo $GH_TOKEN` → deny; write to `/p/.env` → deny |

Behavior covered by the tests: push, force/hard-reset, secret arguments and
assignments, token-shaped strings, printing token variables, environment dumps,
nested `bash -c`, heredoc bodies ignored, quoted text not mistaken for commands,
deny-over-ask precedence, reasons never contain the matched secret, `.env` and
protected-file rules, tests/-fixture ask rule, failing-suite feedback
(`{"decision": "block", ...}`), timeout handling, and that `settings.json`
references existing scripts using `$CLAUDE_PROJECT_DIR`.

**Observed in the live session (one event).** After `.claude/settings.json` was
written, a Bash call that included `git push` was rejected before running with:
`PreToolUse:Bash hook error: git push is blocked by the project guard (CLAUDE.md:
never push without explicit user approval). Ask the user to run it themselves with
`! git push ...`.` Nothing in that call ran (the commit in the same command did not
happen; `git status` afterwards showed the changes still staged and `HEAD` unchanged
at `18ff7d2`). So the hooks became active in the running session without a restart,
and `guard_bash`'s deny path works through Claude Code's own shell on Windows,
including the `python "$CLAUDE_PROJECT_DIR/..."` command line. An earlier
`git add -A` in the same session ran without a prompt *before* the guard became
active, so it is not evidence either way for the `ask` path.

**Not verified live:** `guard_write` (deny/ask on real Write/Edit calls), the
`ask` prompts (`git commit`, `git add`, `gh pr create`), and `run_tests` firing after
a real edit. Those are covered by the unit tests and subprocess smoke tests above.

**Dependency vulnerability check (closes CR-8).** `pip_audit` is not installed and
was not installed. Instead, the public OSV database (`https://api.osv.dev`) was
queried with exact package name and version only (`querybatch` and `query`), and
advisory details were read from `/v1/vulns/<id>`. The responses were treated as
untrusted data; only IDs, aliases, summaries and fixed versions were read. Package
list from `python -m pip list --format=freeze` (the project virtualenv):
`api-doc-sync==0.1.0`, `pip==25.2`, `PyYAML==6.0.5`.

| Source | Package == version | Advisories (OSV) |
|---|---|---|
| `requirements.txt` / `pyproject.toml` runtime dependency, installed | `PyYAML==6.0.5` | **0** |
| declared floor `PyYAML>=6.0.2,<7.0.0` | `PyYAML==6.0.2` | **0** |
| `pyproject.toml` `[build-system]` floor `setuptools>=69` | `setuptools==69.0.0` | **7 IDs** (GHSA-5rjg-fvgr-3xxf, GHSA-cx63-2mw6-8hw5, GHSA-h35f-9h28-mq5c, GHSA-xmj3-9gf7-h52w plus PYSEC aliases); highest fixed version listed 84.1.0 |
| local virtualenv tool | `pip==25.2` | **12 IDs** (6 GHSA with PYSEC aliases, e.g. GHSA-4xh5-x5gv-qwph fixed in 25.3, GHSA-58qw-9mgm-455v fixed in 26.1); highest fixed version listed 26.2.0 |

Reading: the **runtime dependency is clean**. The two findings are the build-system
floor (CR-10, nothing changed) and the local pip (CR-11, not a project
dependency). Limits of the check: it covers only versions queried (not the version
CI resolves on each run); `wheel` has no floor and was not queried; OSV coverage is
only as current as its database on 2026-12-23; the transitive closure of PyYAML is
empty (it has no dependencies), so nothing else was queried.

### O. Test results on `main` after PR #2 was merged (2026-12-23)

PR #2 was merged as merge commit `cb77264`; the feature branch was deleted. Both
suites were then run on `main` at `cb77264` (working tree on `main`, project
`.venv` Python).

| Command | Result |
|---|---|
| `python -m unittest discover -s tests -v` | `Ran 293 tests in 7.387s`, **OK**, exit 0 |
| `python -m unittest discover -s tests/integration -v` | `Ran 7 tests in 3.577s`, **OK**, exit 0 |

The 293 equals the pre-merge branch result (224 earlier tests + 69 in
`tests/test_hooks.py`). The 7 integration tests (3 end-to-end workflow, 4 mock
application fixture) match the pre-merge result. Lines such as `{"has_drift":
false}` and `Technical Profile generated.` in the full-suite output come from
tests that exercise the apps; they are not errors.

**Re-run at `873c8c6`** (`main` after PR #3 merged; PR #3 only added this section):

| Command | Result |
|---|---|
| `python -m unittest discover -s tests -v` | `Ran 293 tests in 11.098s` (about 11.1s), **OK**, exit 0 |

The `{"has_drift": false}` and `Technical Profile generated.` lines printed at the
end of that run are expected output from tests that exercise the apps; they are
not errors. The integration suite was not re-run at `873c8c6`.

Not run on `main`: hosted CI for the merge commit itself (hosted results were
checked only for the PR branch, section N and the PR #2 comments), and the
`compileall` and YAML/JSON validation checks.

---

# Earlier verification record (historical — before 2026-12-23)

The sections below are retained for traceability. Where they conflict with the
run above (for example the 162-test count and `git diff --check`), the run
above governs. They were not re-executed in this pass.

## 1. Local automated test suite

Command:

```powershell
python -m unittest discover -s tests -v
```

Recorded result:

**162 tests passed.**

The suite covers the API Documentation Sync implementation, Technical Profile functionality, configuration, OpenAPI processing, semantic drift detection, reporting, security controls, and integration behavior.

## 2. Python compilation

Command:

```powershell
python -m compileall -q src tests
```

Recorded result: **Passed.**

## 3. Git diff validation

Command:

```powershell
git diff --check
```

Recorded result: **Passed** in this remediation.

## 4. YAML validation

Command:

```powershell
python -c "import yaml, pathlib; files=['.github/workflows/api-doc-sync.yml','.github/workflows/api-doc-sync-report.yml','.github/doc-sync.yml']; [yaml.safe_load(pathlib.Path(f).read_text(encoding='utf-8')) for f in files]; print('YAML valid')"
```

Recorded result: **Both Actions workflows and the sync configuration YAML
valid.**

## 5. Local API documentation drift demonstration

The mock application exposes:

- `GET /health`
- `GET /patients`
- A `Patient` schema with `patient_id`, `first_name`, `email`, and `phone` fields.

The generated drift report recorded:

- Added path: `/patients`
- Added operation: `GET /patients`
- Added schema: `Patient`
- Added schema fields: `email`, `first_name`, `patient_id`, and `phone`
- Changed fact groups: `paths`, `operations`, and `schemas`
- `has_drift`: `true`
- `missing_baseline`: `false`
- `missing_facts`: empty

The CLI returned exit code `1`, as expected when documentation drift is detected.

A separate clean-baseline scenario was also tested and returned exit code `0`.

## 6. Hosted GitHub Actions demonstration (before remediation)

Pull request:

[PR #4 â€” Demo: Detect API documentation drift](https://github.com/jegatheshsakthivelarunachalam/capstone_aj/pull/4)

Recorded historical workflow behavior:

- **Generate and check API documentation:** Failed as expected because the demonstration intentionally introduces API documentation drift.
- **Report API documentation drift:** Succeeded.
- The pull-request comment displayed detailed changes, including `GET /patients` and the added `Patient` schema fields.

The demonstration validates both drift detection and successful reporting.

PR #4 is intentionally a drift demonstration. It must not be merged as-is because it introduces deliberate drift.

## 7. GitHub Copilot SDLC assets

The repository includes:

- Project-wide Copilot instructions.
- Requirements Analyst agent.
- API Documentation Sync Engineer agent.
- SDLC Reviewer agent.
- Technical Profile Builder agent.
- Requirements, architecture, design review, implementation plan, implementation, PR description, and verification prompts.
- API Documentation Sync skill.
- GitHub Technical Profile skill.

These assets provide structured guidance for the development lifecycle. Their presence does not by itself prove that every agent, prompt, or skill was executed during implementation.

## 8. Known limitations and unresolved risks

1. **Workflow trust boundary:** The PR build uses read-only permissions and
   trusted default-branch engine code; write-capable reporting is isolated in a
   default-branch `workflow_run` workflow. Its input artifact remains
   untrusted. The reporter validates size/schema and only publishes bounded
   status/counts, but it does not independently recompute API facts. Require
   the API Documentation Sync check and maintainer review for changes to the
   PR build workflow before relying on its result.
2. **Fork pull requests:** Repository secrets are not available to fork pull
   requests. Comment delivery still depends on repository permission settings.
3. **No automatic documentation commits:** The system generates reports and patches but does not automatically commit or push generated documentation.
4. **Python version coverage:** Python 3.10 was not available for local verification. Refer to the hosted test workflow for its version-specific result.

## 9. Remediation follow-up

The approved remediation addressed request-body extraction, tags and declared
OpenAPI ordering, summary-only comments, missing-fact counts, and workflow
permissions/reporting isolation. It preserved compatibility with existing
metadata that has no tag or missing-fact fields.

Post-remediation checks actually executed:

| Check | Result |
|---|---|
| `python -m unittest discover -s tests -v` | **162 passed** |
| `python -m unittest discover -s tests\integration -v` | **7 passed** |
| `python -m compileall -q src tests` | **Passed** |
| Parse both workflows and `.github/doc-sync.yml` with PyYAML | **Passed** |
| `git diff --check` | **Passed** |
| `git status -- docs/api.md src/doc_sync_capstone` | **No changes** |
| Hosted execution of the new protected reporter | **NOT VERIFIED** |

The committed API documentation baseline was not overwritten. No files under
`src/doc_sync_capstone/` were changed. No commit, push, merge, or PR was
created.

## 10. Overall verification status

The local remediation suite, integration tests, compilation, YAML validation,
and whitespace check passed. The updated GitHub Actions workflow has only been
validated locally; no hosted run of the protected reporter was available in
this remediation.

The earlier hosted PR demonstration confirms that the former build detected
intentional drift. The new protected reporter's hosted execution remains
**NOT VERIFIED**.

The remaining trust limitation is documented above: the report artifact is
untrusted and the PR build workflow can be changed by a contributor, so
repository branch protection and review policy are required.
