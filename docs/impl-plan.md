# Implementation Plan

## Document status

- **Status:** Approved by the user in chat on 2026-12-23, including the OQ-8
  default (keep `changes` for candidate detail; add `baseline_changes`).
- **Source documents:** [requirements.md](./requirements.md) (§1–15, including
  FR-27 to FR-39, TP-*), [architecture.md](./architecture.md) (§1–14, A1–A10),
  [design-review.md](./design-review.md) (R1–R8, decisions D1–D4).
- **Supersedes:** the 2026-12-07 plan, kept unchanged at the end of this file
  under "Historical plan". That plan was never approved, and the code has
  since resolved most of its tasks (see design-review R1).
- **Authorization:** the plan is approved, but implementation starts only when
  the user runs `/implement`. The pipeline stops for approval after each step.
- **Not a git repository:** `git diff` cannot be used as evidence. "Unchanged"
  claims use file hashes (T0).

## 1. Scope

In scope (approved): FR-27 to FR-39 for API Documentation Sync; the Technical
Profile baseline (TP-*) as **tests and verification only**; tests for every new
or changed function (`CLAUDE.md`).

Out of scope: changes to `src/doc_sync_capstone/` behavior, credentialed CI
fetch (DR-05/DR-08 stay fail-closed), Patient API 4xx/5xx and business rules,
Confluence publishing, auto-commit, OpenAPI 2.0, external `$ref`, any task not
listed in section 3.

## 2. Already satisfied (verify only, do not rebuild)

| Item | Evidence observed 2026-12-23 |
|---|---|
| `has_drift = baseline OR candidate`, exit 1 on drift | `cli.py` `run()` |
| One read-only job; named artifacts only; 5-day retention | `api-doc-sync.yml` |
| Reporter validates the OR relationship | `api-doc-sync-report.yml` |
| Missing facts exit 1 (FR-37 behavior) | `cli.py` `elif has_drift or missing_facts` — no test confirmed (T1) |
| Profile fails explicitly, writes nothing on error | `profile.py` `main()` |
| Unit suite: 176 tests OK | run 2026-12-23 |

## 3. Tasks in dependency order

Priority: P1 = required by an approved FR; P2 = verification/hygiene.
Every task ends with the completion evidence listed; "run the suite" means
`python -m unittest discover -s tests -v` and a report of the actual output.

### T0 — Baseline and guard rails (P1) — no prerequisites

- Record the current suite result and a SHA-256 hash of every file in
  `src/doc_sync_capstone/` and `tests/test_profile.py`.
- **Evidence:** pasted suite summary (expect 176 OK) and the hash list in
  `docs/verification.md`.

### T1 — Missing facts block the check (FR-37, AC-S6) (P1) — prereq T0

- Behavior already exists. Add/confirm tests in `test_cli.py`: a document with
  a missing fact and no drift gives exit code 1; no missing fact and no drift
  gives 0.
- **Evidence:** the new tests pass; the suite is green.

### T2 — Missing-baseline message (AC-S3, DR-13) (P1) — prereq T0

- `cli.main`: print an explicit stderr message when `missing_baseline` is true
  (exit code stays 1). No change to FR-31 behavior for invalid baselines.
- **Evidence:** a test asserting the message text and exit 1; no baseline
  content in the message.

### T3 — Baseline change detail in the report (FR-38, AC-S7) (P1) — prereq T0

- `cli.run`: include baseline comparison detail (twelve added/removed/modified
  categories) in the report alongside candidate detail, using
  `drift._compare_details` output that already exists.
- **OQ-8 resolved (user, 2026-12-23):** keep `changes` (candidate detail) and
  add `baseline_changes`.
- **Evidence:** a baseline-only drift test shows `baseline_changes` populated
  with the expected category entries and no names outside the allowed keys.

### T4 — Patch status (FR-39, AC-S8, DR-12) (P1) — prereq T3 (same report-schema change)

- Compute the patch safety result once. Replace `patch_path` with
  `patch_status` ∈ {`published`, `withheld_unsafe`, `not_applicable`}.
  `cli.main` must write the patch only for `published`, and the report must
  never hold a temp-directory path.
- **Evidence:** tests for each of the three statuses, including a patch
  containing an `authorization:` marker that yields `withheld_unsafe`.

### T5 — Reporter update (FR-22, FR-38, FR-39) (P1) — prereq T3, T4

- `api-doc-sync-report.yml`: update the exact allowed-key list and validation
  for the new fields; show bounded added/removed/modified **counts** per
  category (no names, no spec content); link the patch only when
  `patch_status === "published"`; state the reason when withheld.
- Update `test_workflow.py` / `test_report.py` to match.
- **Evidence:** workflow tests pass; YAML parses; a test asserts the comment
  contains counts only, omits the patch link when withheld, and rejects an
  unknown key and an inconsistent aggregate.

### T6 — Coverage audit and gap tests for FR-27 to FR-36 (P1) — prereq T1–T5

- Build a requirement → test table. Add tests only where a requirement has none
  (candidates to check: AC-S2 no secret in JSON report/patch, AC-S5 no secret
  in argv/startup command, FR-32 no commit/push step in workflows).
- **Evidence:** table in `docs/verification.md` naming the real test for each
  requirement, or "Not Found" where none exists and the test added.

### T7 — Technical Profile verification, tests only (TP-AC-01 to 07) (P2) — prereq T0

- Map TP-AC-01 to 07 to existing tests (26 exist in `tests/test_profile.py`).
  Add tests only for gaps, e.g. output-write failure exit 1 (TP-FR-13) and no
  output file on error (TP-AC-06). No change under `src/doc_sync_capstone/`.
- **Evidence:** the table, the passing tests, and a hash comparison proving
  `src/doc_sync_capstone/` is unchanged from T0.

### T8 — Verification record and final run (P1) — prereq T1–T7

- Run the suite, `python -m compileall -q src tests`, and YAML validation of
  the three config/workflow files. Update `docs/verification.md` (it
  currently records 162 tests and a `git diff --check` that does not apply).
- **Evidence:** actual command output pasted into `docs/verification.md`; no
  check is claimed that was not run.

## 4. Blocked or deferred items

| Item | Reason | Needed from user |
|---|---|---|
| T3, T4, T5 | OQ-8 resolved 2026-12-23; no longer blocked | None |
| Create `.claude/hooks/` and `settings.json` (DR-14) | **Done 2026-12-23** on `feature/capstone-rubric-gaps` (OQ-5 resolved by user request) | None |
| Remove `fetch_artifact.py` (DR-15) | OQ-6 undecided | Decide |
| Rename artifact to `api-doc-sync-summary.json` | OQ-7 undecided | Decide; plan keeps `api-doc-sync-report.json` |
| Comment-update condition | OQ-4 | `Not Found` in source |
| Patient 4xx/5xx and business rules | OQ-1, no source | Out of scope |
| Technical Profile default output path | OQ-3 | Out of scope (baseline) |
| Credentialed CI fetch | DR-08 isolation unresolved | Out of scope; stays fail-closed |
| Technical Profile file-count cap | D4 accepted risk | None |

OQ-8 is resolved. Remaining open items are the deferred rows above.

## 5. Dependency order

```
T0 ─┬─ T1 ─────────────┐
    ├─ T2 ─────────────┤
    ├─ T3 ─ T4 ─ T5 ┼─ T6 ─ T8
    └─ T7 ─────────────┘
```

T1, T2 and T7 can run in parallel with each other. T3 to T5 are sequential
because they share the report schema.

## 6. Overall completion criteria

- [ ] FR-37 to FR-39 each have a passing test traced in `docs/verification.md`.
- [ ] The suite passes with actual output recorded (baseline 176 tests).
- [ ] `src/doc_sync_capstone/` hashes equal the T0 hashes.
- [ ] No secret, raw response body, or temp path appears in the report or patch.
- [ ] The reporter rejects unknown keys and inconsistent aggregates.
- [ ] No commit, push, or PR was made.
- [ ] No file outside the tasks above changed.

## 7. Risks

| Risk | Mitigation |
|---|---|
| Report schema change breaks the reporter | Change `cli`, reporter, and tests in one reviewed step (T3→T5) |
| Reporter and CLI patch decisions diverge | Compute the status once in `run()` (T4) |
| Unverified claim of coverage | T6/T7 tables must cite real test names |
| Verification doc claims stale facts | T8 rewrites it from real output |

---

# Historical plan (2026-12-07, superseded, never approved)

The text below is kept for traceability. Where it conflicts with the plan
above, the plan above governs.

# Implementation Plan: Automated API Documentation Sync

## Document status

- **Status:** Proposed implementation plan
- **Approval state:** Awaiting explicit approval
- **Source documents:**
  - [requirements.md](./requirements.md)
  - [architecture.md](./architecture.md)
  - [design-review.md](./design-review.md)
- **Approved source:** EPAM Knowledge Base page `3024974607`,
  "Automated API Documentation Synchronization"

This plan describes implementation work only. It does not authorize implementation
until approved.

## 1. Objectives

The implementation must:

1. Correct baseline and candidate drift semantics.
2. Replace the two-job raw-artifact workflow with one read-only Windows job.
3. Isolate trusted configuration, credential policy, and PR-controlled code.
4. Keep raw OpenAPI temporary and never upload it.
5. Upload only a bounded report and a safe unified-diff patch.
6. Validate aggregate drift as the logical OR of baseline and candidate drift.
7. Preserve the independent Technical Profile Generator.
8. Preserve the confirmed Patient API contract while leaving exact 4xx/5xx
   responses and patient business workflows unresolved.

## 2. Current implementation gaps

| ID | Confirmed gap | Approved target |
|---|---|---|
| IP-01 | `src/api_doc_sync/cli.py` sets `has_drift` from candidate drift and lets baseline-only drift pass. | Compute baseline and candidate drift separately; set `has_drift = baseline_has_drift OR candidate_has_drift`; fail when either is true. |
| IP-02 | `.github/workflows/api-doc-sync.yml` has `fetch-openapi` and `analyze-docs` jobs. | Use one read-only `api-doc-sync` job for fetch, analysis, and report/patch creation. |
| IP-03 | Raw `build/openapi.json` is uploaded as `openapi-spec`; the second job uploads all of `build/`. | Keep raw OpenAPI in a temporary directory and upload only explicitly named sanitized report and patch files. |
| IP-04 | The workflow does not wire credentials or OIDC, and `fetch_artifact.py` supplies an empty environment. | Implement protected credential policy and trusted credential injection only in permitted contexts. |
| IP-05 | PR configuration and trusted analysis configuration can differ. | Compose one effective configuration: validated non-secret PR run settings plus protected base-branch authentication/destination policy. |
| IP-06 | `.github/workflows/api-doc-sync-report.yml` requires aggregate drift to equal candidate drift. | Require `has_drift === (baseline_has_drift || candidate_has_drift)`. |
| IP-07 | Tests expect the old two-job workflow and baseline-only-pass behavior. | Replace assertions with single-job, truth-table, artifact, and reporter validation tests. |
| IP-08 | Artifact upload is directory-wide and unsafe-patch withholding is not enforced. | Use an explicit allowlist and withhold patches that cannot be safely and accurately sanitized. |
| IP-09 | The credential boundary for one-job PR application execution is not physically enforceable. | Fail closed unless the implementation mechanism proves credentials are unavailable to PR code. |

## 3. Files expected to change

### 3.1 Workflow files

- `.github/workflows/api-doc-sync.yml`
  - Replace the two-job workflow with one read-only Windows job.
  - Add the approved path filters, including
    `tests/integration/mock_app.py`.
  - Check out the trusted engine, PR base documentation, and PR application
    from separate locations.
  - Run fetch and analysis in the same job.
  - Use `contents: read` and no PR write permissions.
  - Upload only allowlisted report and patch files.
  - Never upload raw OpenAPI, candidate Markdown, the canonical model, or
    unbounded logs.

- `.github/workflows/api-doc-sync-report.yml`
  - Validate the report schema and aggregate drift OR relationship.
  - Continue to run in protected `workflow_run` context.
  - Continue to perform no PR checkout or PR code execution.
  - Preserve bounded summary-only comment behavior.

### 3.2 API sync implementation

Likely changes, subject to implementation validation:

- `src/api_doc_sync/cli.py`
  - Produce separate baseline and candidate drift booleans.
  - Set aggregate `has_drift` to their logical OR.
  - Fail for missing baseline/candidate documents and missing facts according
    to the approved strict drift semantics.
  - Produce the sanitized report and patch.

- `src/api_doc_sync/openapi.py`
  - Preserve authentication adapters.
  - Enforce destination allowlisting and credential isolation.
  - Prevent credentials or authorization headers from reaching PR application
    startup processes.
  - Maintain 10 MB streaming and the approved retry behavior.

- `src/api_doc_sync/config.py`
  - Validate PR non-secret run settings.
  - Preserve protected authentication policy and secret mappings.
  - Reject credential values embedded in repository configuration.
  - Prevent PR configuration from overriding protected auth or destination
    policy.

- `src/api_doc_sync/fetch_artifact.py`
  - Support the single-job fetch-and-analysis path.
  - Keep raw OpenAPI temporary unless this entry point is removed or folded
    into the CLI.

- `src/api_doc_sync/lifecycle.py`
  - Continue to start only the PR application.
  - Keep credentials and secret-shaped environment variables out of application
    process configuration.
  - Improve process-tree cleanup if required.

- `src/api_doc_sync/github_report.py`
  - Emit separate baseline/candidate drift fields and aggregate `has_drift`.
  - Generate a safe unified diff.
  - Support unsafe-patch withholding.

- `src/api_doc_sync/security.py`
  - Centralize redaction at rendering, diff, temporary, log, report, and
    artifact boundaries.

- `src/api_doc_sync/drift.py`
  - Preserve separate baseline/candidate fact comparisons.
  - Ensure missing baseline handling remains an explicit failure.

### 3.3 Tests expected to change

- `tests/test_api_doc_sync/test_cli.py`
- `tests/test_api_doc_sync/test_workflow.py`
- `tests/test_api_doc_sync/test_report.py`
- `tests/test_api_doc_sync/test_security.py`
- `tests/test_api_doc_sync/test_openapi_fetch.py`
- `tests/test_api_doc_sync/test_config.py`
- `tests/test_api_doc_sync/test_lifecycle.py`
- `tests/integration/test_api_doc_sync_e2e.py`
- `tests/integration/test_api_doc_sync_fixture.py`
- `tests/integration/mock_app.py` only if trigger/fixture behavior requires a
  test-fixture update

No production implementation file under `src/doc_sync_capstone/` is expected
to change.

## 4. Secure configuration and credential isolation

### 4.1 Configuration trust split

PR-controlled configuration may provide only validated non-secret run settings:

- `startup_command`
- `openapi_url`
- `output_path`
- `health_check_url`
- shell selection
- non-secret environment overrides

Protected base-branch configuration controls:

- authentication mode
- secret-name mappings
- OAuth2/OIDC settings
- credential-eligible destination policy
- redirect policy

The effective configuration must be validated once. PR values must not change
authentication policy or add a credential destination.

### 4.2 Credential delivery

Repository secrets and OIDC-generated credentials must be available only to the
trusted fetch component when protected policy allows the destination.

Required boundaries:

- never pass credentials to `startup_command`;
- never pass credentials in command-line arguments;
- never export credentials to the full PR application process environment;
- never send credentials to a local PR application or its OpenAPI endpoint;
- never send credentials across an unapproved redirect;
- never log authorization headers or credential values;
- fail with a sanitized error when required credentials are unavailable;
- do not use an anonymous fallback for an explicitly authenticated request.

Until an enforceable isolation mechanism exists, the workflow must not grant
`id-token: write` or repository secrets to the job that executes PR code.
The unauthenticated local Patient API fixture remains the supported capstone
mode.

OAuth2/OIDC provider details must remain explicitly configured. The
implementation must not infer token endpoints, audiences, identities, or
credential mappings.

## 5. Single-job workflow design

Replace the `fetch-openapi` and `analyze-docs` jobs with one read-only job.

The job sequence is:

1. Activate for the approved pull-request path list.
2. Add `tests/integration/mock_app.py` as an additional trigger.
3. Check out the trusted API sync engine from the default branch.
4. Check out PR base documentation and PR application code separately.
5. Set `contents: read` and `persist-credentials: false`.
6. Set up Python and install dependencies from the trusted engine.
7. Load PR non-secret run settings.
8. Load protected authentication and destination policy from base configuration.
9. Start the PR application using a configured shell.
10. Perform readiness checks for up to five minutes.
11. Fetch and validate the live OpenAPI document.
12. Process the document in temporary storage.
13. Render candidate Markdown only in temporary storage.
14. Compare live facts with base-commit and PR-head `docs/api.md`.
15. Compute baseline drift, candidate drift, and aggregate drift.
16. Generate the report and a safely sanitized unified diff.
17. Upload only the bounded report and patch allowlist.
18. Return success or failure based on aggregate drift and other required failures.
19. Invoke the existing protected `workflow_run` reporter as completed workflow
    metadata.
20. Clean temporary files and application process trees.

The workflow must continue to use `pull_request`, not
`pull_request_target`.

## 6. Raw OpenAPI temporary storage and artifact handling

The raw OpenAPI response may exist only inside the read-only job's temporary
processing boundary.

Implementation rules:

- stream the response and enforce the 10 MB limit;
- process JSON/YAML from a temporary file or bounded in-memory representation;
- never download raw OpenAPI into a second job;
- never upload raw OpenAPI as a named artifact or directory entry;
- never place raw OpenAPI in the report JSON;
- never include raw OpenAPI in comments or logs;
- clean raw and candidate temporary content on success and failure;
- upload no candidate Markdown or canonical JSON model.

Explicit upload allowlist:

- `api-doc-sync-report.json`
- `docs-api.patch`, if the patch is safe and accurate

Patch artifacts should be retained for five days. The report artifact is
bounded, sanitized, and schema-validated by the protected reporter.

## 7. Drift implementation

### 7.1 Two comparisons

Baseline drift:

- live OpenAPI facts versus `docs/api.md` from the PR base commit.

Candidate drift:

- live OpenAPI facts versus `docs/api.md` from the PR head.

Both comparisons must be reported independently.

### 7.2 Aggregate result

For every combination:

| Baseline drift | Candidate drift | Aggregate `has_drift` | Required check |
|---|---|---|---|
| false | false | false | Pass only when required docs/facts are present |
| true | false | true | Fail |
| false | true | true | Fail |
| true | true | true | Fail |

The implementation must not allow candidate documentation to suppress baseline
drift or candidate drift to pass a stale baseline.

Missing baseline or candidate documentation remains an explicit failure.
Missing facts follow the requirements: render `Not Found`, report findings,
and retain the approved strict-failure behavior for required facts in the
architecture until the requirements are separately clarified.

## 8. Safe patch generation

Before patch generation:

- apply consistent redaction to API text and known secrets;
- escape Markdown and HTML-sensitive content;
- avoid including endpoint or schema text in the comment if unsafe;
- generate the unified diff against the base-commit `docs/api.md`.

Before upload:

- verify that the patch is a unified diff;
- verify that no known credential-like values or raw response bodies remain;
- verify that redaction does not remove facts needed to make the patch accurate;
- withhold the patch when sanitization is misleading or unsafe;
- include a safe status in the report rather than exposing a sensitive reason.

The reporter must link to the patch only when the patch artifact exists. It
must never embed patch content in the PR comment.

## 9. Reporter validation

The protected reporter must:

- consume only the named report artifact;
- enforce a report size limit;
- require exact allowed fields;
- validate boolean and count fields;
- validate count ranges;
- validate `has_drift` as
  `has_drift === (baseline_has_drift || candidate_has_drift)`;
- reject an aggregate inconsistent with the two individual flags;
- reject a successful originating run for an aggregate-drift report;
- reject a successful run for missing baseline or candidate documents;
- reject a successful run when missing facts remain;
- never check out or execute PR code;
- never receive raw OpenAPI content;
- produce a visible reporter failure for invalid data;
- leave the original required check result unchanged.

## 10. Required tests

### 10.1 Unit tests

- PR/base/candidate configuration validation.
- Protected base configuration cannot be overridden.
- Secret values cannot enter repository config.
- Authentication modes and credential destination allowlisting.
- Baseline-only, candidate-only, both, and neither drift truth table.
- Missing baseline and missing candidate behavior.
- Missing-fact reporting and redaction.
- OpenAPI 3.0/3.1 JSON/YAML parsing.
- Local/external/circular/deep `$ref` handling.
- 10 MB, 500-path, 500-schema, 5 MB, and 50,000-line limits.
- Markdown source-order generation and escaping.
- Unified-diff generation and patch withholding.
- Four-attempt fetch and fixed retry delay.
- Process startup, readiness timeout, and process-tree cleanup.

### 10.2 Workflow smoke tests

- Exactly one read-only PR job in `api-doc-sync.yml`.
- `pull_request` trigger and no `pull_request_target`.
- `windows-latest`.
- Approved PR path filters plus `tests/integration/mock_app.py`.
- No PR write permission or checkout credentials.
- Base and PR checkouts from the correct revisions.
- PR app never receives credentials or OIDC.
- One-job fetch and analysis has no raw OpenAPI artifact handoff.
- Explicit upload allowlist and five-day patch retention.
- Protected reporter remains in `workflow_run`.
- Reporter does not checkout PR code.
- Reporter validates aggregate drift OR semantics.
- Candidate/patch behavior and comment behavior remain separate.

### 10.3 Integration tests

- Live mock app no-drift flow.
- Live mock app candidate-drift flow.
- Live mock app baseline-drift flow.
- Both-drifts flow.
- Malformed OpenAPI fail-closed flow.
- OpenAPI 3.1 Patient fixture operations and schema.
- Missing-fact `Not Found` rendering.
- Artifact allowlist and temporary-storage cleanup.
- Temporary patch withholding for a redaction-unsafe patch.

`tests/integration/mock_app.py` remains a test fixture. It must not be treated
as a production Patient API implementation.

### 10.4 Security tests

- Credentials absent from logs, Markdown, diffs, reports, comments, and artifacts.
- Authorization headers absent from logs and temp output.
- Raw OpenAPI absent from every uploaded artifact.
- Secret-like text is redacted before all output surfaces.
- External `$ref` performs no network fetch.
- Circular/deep `$ref` handling terminates.
- Fork PR has no secrets or write permission.
- Credentialed fetch rejects the local PR application destination.
- Protected auth policy cannot be changed by PR configuration.
- Redirect credentials remain inside the credential destination allowlist.
- Temporary files are cleaned on ordinary, timeout, and exception paths.

## 11. Implementation sequence

### Phase 1 — Drift and reporter correctness

1. Update `src/api_doc_sync/cli.py` to compute and report both drift signals.
2. Set aggregate `has_drift` to baseline OR candidate.
3. Update baseline/candidate exit semantics.
4. Update `tests/test_api_doc_sync/test_cli.py` truth-table assertions.
5. Update the reporter aggregate validation.
6. Update `tests/test_api_doc_sync/test_workflow.py` and reporter tests.

Exit when all four truth-table cases pass and the reporter rejects inconsistent
aggregate status.

### Phase 2 — Safe output and artifact boundary

1. Centralize report and patch allowlisting.
2. Remove raw OpenAPI and directory-wide uploads.
3. Implement unsafe-patch withholding.
4. Verify redaction across Markdown, diff, report, log, and temporary output.
5. Update security and report tests.

Exit only when no raw OpenAPI or canonical model can appear in uploaded
artifacts.

### Phase 3 — Configuration trust split

1. Split PR non-secret run settings from protected authentication policy.
2. Remove credential values from the repository configuration contract.
3. Validate secret-name references and credential-eligible destinations.
4. Reject PR attempts to broaden auth or destination policy.
5. Update configuration tests.

Exit only when protected configuration wins over every PR auth and
destination setting.

### Phase 4 — Credential isolation

1. Implement a trusted fetch credential context.
2. Reject credentials for the local PR application destination.
3. Implement no-auth, Bearer, Basic, API-key, and OAuth2 modes where
   explicitly configured.
4. Keep OIDC/provider details explicit.
5. Fail closed for unavailable credentials or unsupported isolation.
6. Add credential and fork-security tests.

Exit only when the implementation proves credentials cannot reach PR startup
code or the local PR application.

### Phase 5 — Single-job workflow

1. Replace the two workflow jobs with one read-only job.
2. Keep separate trusted, base, and PR checkouts within that job.
3. Move fetch and analysis into that job.
4. Remove raw OpenAPI artifact transfer.
5. Add the mock fixture as an extra trigger.
6. Upload only the report and patch allowlist.
7. Update workflow smoke tests.

Exit only when there is one sync job, no raw OpenAPI upload, and the protected
reporter remains separate.

### Phase 6 — Verification and acceptance

1. Run focused unit and security tests.
2. Run workflow fixture validation.
3. Run integration tests for success, drift, malformed input, and cleanup.
4. Verify artifact names and retention.
5. Verify no source changes under `src/doc_sync_capstone/`.
6. Run the full existing test suite after focused changes pass.

## 12. Acceptance criteria

The implementation is accepted only when:

- [ ] One read-only Windows PR job performs fetch and analysis.
- [ ] `fetch-openapi` and `analyze-docs` no longer exist as separate jobs.
- [ ] Raw OpenAPI never crosses a workflow artifact boundary.
- [ ] Only the report and optional safe patch are uploaded.
- [ ] The patch is retained for five days.
- [ ] Unsafe patches are withheld.
- [ ] Baseline drift, candidate drift, and aggregate drift are separate fields.
- [ ] `has_drift` is baseline OR candidate.
- [ ] All four drift truth-table cases have tests.
- [ ] Baseline-only drift fails.
- [ ] Candidate-only drift fails.
- [ ] Both-drift fails.
- [ ] No-drift passes only with required docs/facts present.
- [ ] The protected reporter validates the aggregate OR relationship.
- [ ] The reporter never checks out or executes PR code.
- [ ] PR configuration cannot override protected auth or destination policy.
- [ ] Credentials cannot reach PR startup code or PR local endpoints.
- [ ] Authentication is disabled/fail-closed until secure isolation is proven.
- [ ] Patient API remains no-auth and a test/mock contract.
- [ ] Unspecified Patient 4xx/5xx and business workflows remain unresolved.
- [ ] `tests/integration/mock_app.py` remains an extra workflow trigger.
- [ ] `src/doc_sync_capstone/` remains unchanged and independent.
- [ ] Mandatory unit, workflow, integration, and security tests pass.
- [ ] No commit or push is made.

## 13. Preserved scope

The following are out of implementation scope:

- production Patient API implementation;
- patient business-rule implementation;
- exact Patient API 4xx/5xx contracts;
- automatic `docs/api.md` commit or merge;
- Confluence publishing;
- OpenAPI 2.0;
- external `$ref` fetching;
- automatic infrastructure deployment;
- changes to `src/doc_sync_capstone/`;
- changes to requirements or architecture documents.

## 14. Remaining decisions and assumptions

1. Missing-fact blocking semantics remain the approved architecture behavior
   unless the requirements are amended; exact policy ambiguity should not be
   silently converted into a new requirement.
2. Provider-specific OAuth2/OIDC configuration is unresolved and must be
   supplied by protected configuration rather than inferred.
3. The enforceable credential-isolation mechanism is a prerequisite for
   enabling credentials on a job that executes PR code. If GitHub Actions
   cannot establish that mechanism, credentials remain disabled.
4. The Patient API contract is a test/mock API contract only; it is not
   evidence of a production patient service.

## 15. Requirements coverage

| Requirement area | Plan coverage |
|---|---|
| FR-1–4 | Configuration, shell, trigger, and mock-fixture trigger planning |
| FR-5–9 | Single-job lifecycle, readiness, fetch, format, and version handling |
| FR-10–12 | Protected auth policy, credential mapping, retry behavior |
| FR-13–17 | Extraction, missing facts, `$ref`, validation, source-order Markdown |
| FR-18 | Credential/raw-body redaction and artifact allowlisting |
| FR-19–21 | Base/candidate drift and strict OR failure behavior |
| FR-22–26 | Protected summary reporter, patch links, retention, permissions |
| PAC-FR-01–08 | Patient contract preservation and unresolved-fact handling |
| PAC-AC-01–06 | Patient API integration fixtures and acceptance tests |
| NFR 3.1–3.5 | Numeric limits, security, reliability, determinism, and CI testing |
