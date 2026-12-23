# Design Review: Automated API Documentation Sync

## Review status

- **Status:** Approved design review
- **Review date:** 2026-12-07
- **Scope:** Compare the approved requirements and architecture with the current
  implementation, workflows, tests, and available Patient API source evidence.
- **Changes made by this review:** This document only. No implementation,
  workflow, test, requirements, or architecture files were changed.

## Executive summary

The approved target architecture captures the required strict drift behavior,
single-job fetch and analysis, protected reporting, sanitized artifacts, and
Patient API boundaries. The current implementation does not yet meet that
target:

- Baseline-only drift can pass the required check.
- Raw OpenAPI content is uploaded in both workflow artifact paths.
- Fetch and analysis still run as separate jobs.
- Authentication is not wired into the workflow.
- The reporter validates aggregate drift as candidate drift only.
- Current tests assert the two-job and candidate-only behavior.

The target architecture also needs a concrete, enforceable credential-isolation
decision for a job that executes pull-request-controlled application code. The
Patient API section exists in the requirements and captures the recorded
contract facts, but source provenance for negative assumptions should be made
explicit.

## Current implementation

| Area | Observed behavior | Evidence |
|---|---|---|
| Workflow | `fetch-openapi` and `analyze-docs` are separate Windows jobs. The first writes `build/openapi.json` and uploads `openapi-spec`; the second downloads it and uploads all of `build/`. | [api-doc-sync.yml](../.github/workflows/api-doc-sync.yml) |
| Drift | The CLI computes baseline and candidate drift separately, but sets `has_drift` from candidate drift and bases its exit code on candidate drift. Baseline-only drift is report-only. | [cli.py](../src/api_doc_sync/cli.py) |
| Reporter | A protected `workflow_run` workflow validates the report and posts a summary comment without checking out PR code. Its schema requires `has_drift === candidate_has_drift`. | [api-doc-sync-report.yml](../.github/workflows/api-doc-sync-report.yml) |
| Configuration | The fetch job loads PR configuration; the analysis job loads configuration from the trusted-engine checkout. | [api-doc-sync.yml](../.github/workflows/api-doc-sync.yml) |
| Authentication | Auth modes are parsed, but the workflow provides no credential/OIDC injection. The artifact fetch path constructs the fetcher with an empty environment. | [config.py](../src/api_doc_sync/config.py), [fetch_artifact.py](../src/api_doc_sync/fetch_artifact.py) |
| Application environment | The lifecycle filters secret-shaped environment variable names before starting the application. This does not constitute a proven isolation boundary for a credentialed fetcher and concurrently running PR code. | [lifecycle.py](../src/api_doc_sync/lifecycle.py) |
| Tests | Workflow tests expect two jobs and an OpenAPI artifact. A CLI test explicitly expects baseline-only drift to pass. | [test_workflow.py](../tests/test_api_doc_sync/test_workflow.py), [test_cli.py](../tests/test_api_doc_sync/test_cli.py) |
| Patient API | The mock fixture provides OpenAPI 3.1.0, `GET /health`, `GET /patients`, and the four documented Patient fields. It is not a production Patient service. | [mock_app.py](../tests/integration/mock_app.py) |
| Technical Profile Generator | Remains a separate application and CLI flow. | [profile.py](../src/doc_sync_capstone/profile.py) |

## Confirmed defects and implementation gaps

### DR-01 — Baseline-only drift passes

**Classification:** Confirmed requirement defect.

FR-21 says any detected drift fails. The approved architecture requires
`has_drift = baseline_has_drift OR candidate_has_drift`. Currently, the CLI
sets aggregate drift from candidate drift and returns success when the
baseline is stale but the PR candidate matches the live API. The existing
baseline-only test asserts this behavior.

**Recommendation:** Make either drift fail the required check, set aggregate
`has_drift` to the logical OR of the individual flags, and align report
generation and validation with that definition.

### DR-02 — Raw OpenAPI content is uploaded

**Classification:** Confirmed requirement defect.

The fetch job uploads `build/openapi.json`; the analysis job uploads all of
`build/`, which can include the downloaded raw document. FR-18 prohibits raw
API response bodies in artifacts.

**Recommendation:** Keep fetch and analysis in one job, retain raw content only
in temporary processing storage, and upload only explicitly named,
sanitized summary and patch files.

### DR-03 — Target single-job workflow is not implemented

**Classification:** Confirmed implementation gap.

The current workflow has two jobs and transfers the raw specification between
them. The workflow tests explicitly assert those two jobs.

**Recommendation:** Implement the approved single read-only PR job and update
workflow tests to assert the target structure, permissions, trigger paths,
temporary-data handling, and artifact allowlist.

### DR-04 — Configuration sources are inconsistent

**Classification:** Confirmed implementation gap.

The fetch job uses `.github/doc-sync.yml` from the PR checkout, while analysis
uses configuration from the trusted-engine checkout. The approved target
allows validated, non-secret PR run settings, while protected base-branch
configuration must control authentication policy, secret mappings, and
credential-eligible destinations.

**Recommendation:** Define and validate a single effective configuration
according to that split. PR values must not override protected authentication
or destination policy.

### DR-05 — Authentication is not operational in the workflow

**Classification:** Confirmed implementation gap; no current credential leak
was established.

The workflow does not provide secrets or OIDC credentials, and
`fetch_artifact.py` supplies an empty environment to its fetcher. The presence
of auth modes in configuration does not make authenticated workflow retrieval
available.

**Recommendation:** Keep authenticated access disabled until its approved
credential path is implemented. Fail clearly when credentials are required but
unavailable; do not silently retry without authentication.

### DR-06 — Reporter drift contract is candidate-only

**Classification:** Confirmed requirement defect.

The reporter accepts a report only when `has_drift` equals
`candidate_has_drift`. This cannot represent the approved aggregate
baseline-or-candidate decision.

**Recommendation:** Validate that aggregate drift equals the logical OR of
both flags, preserve the two individual statuses, and reject inconsistent
reports.

### DR-07 — Artifact allowlist and unsafe-patch withholding are not enforced

**Classification:** Confirmed implementation gap.

The workflow uploads a directory rather than an explicit allowlist. The
sanitization helpers redact recognized patterns, but the current patch
generation path does not withhold a patch when redaction would make it
sensitive or misleading.

**Recommendation:** Upload only the approved summary and patch filenames.
Withhold the patch and report a safe failure if sanitization cannot preserve a
trustworthy patch. Do not upload candidate Markdown, the canonical model, raw
OpenAPI, or unbounded logs.

## Design findings and recommendations

### DR-08 — Credential isolation needs an enforceable boundary

**Classification:** Design gap requiring resolution before enabling
credentials.

The target runs pull-request-controlled application code and fetch/analysis in
one job, yet also describes credentials being available to the fetch component
in permitted contexts. The architecture says credentials must not reach PR
code, but does not establish how that guarantee holds when both processes run
on the same runner. The lifecycle environment filter is helpful but does not
prove isolation from other processes.

**Recommendation:** Do not grant secrets or `id-token: write` to the PR job
that executes untrusted application code unless a reviewed mechanism proves
the application cannot access the credential. The local Patient API remains
unauthenticated. For credentialed integrations, define a trusted execution
boundary and an explicit destination policy; otherwise fail closed. Never send
credentials to the PR application or its local endpoint.

### DR-09 — Missing-fact failure semantics need confirmation

**Classification:** Potential requirements ambiguity, not a confirmed defect.

Requirements FR-14 says missing facts must be rendered as `Not Found`, and
FR-22 calls for missing-fact findings to be reported. They do not explicitly
state that a missing-fact finding independently fails CI. The architecture
requires failure when required facts remain missing, and the CLI fails when
`missing_facts` is non-empty.

**Recommendation:** Confirm whether missing facts are informational or
independently blocking, and trace the chosen rule to an approved requirement.
Do not treat the stricter behavior as implied solely by `Not Found`.

### DR-10 — Drift test requirements are internally ambiguous

**Classification:** Architecture-document inconsistency.

Architecture §14.1 lists baseline/candidate failure-semantics tests as
mandatory, while §14.3 says semantic-drift tests are optional unless separately
approved. The requirements make broader semantic-drift tests optional, while
this review explicitly requires the baseline/candidate gate tests.

**Recommendation:** State that focused tests for all four baseline/candidate
combinations are mandatory. Clarify that only broader semantic-drift test
coverage remains optional, if that distinction is intended.

## Requirements traceability

| Requirement | Approved requirement | Architecture alignment | Current implementation |
|---|---|---|---|
| FR-10/FR-11 | Support configured auth modes; map secret names and source values from Actions secrets or OIDC. | Protected auth policy and credential-eligible destinations are specified; trusted isolation still needs enforcement. | Auth modes parse, but workflow credential/OIDC injection is absent. |
| FR-18 | Exclude credentials, raw response bodies, and startup secrets from logs, comments, Markdown, and artifacts. | Raw response is excluded from target artifacts; named allowlist and unsafe-patch withholding are specified. | Raw OpenAPI is uploaded; whole `build/` is uploaded. |
| FR-19/FR-20 | Compare supported API operation/schema facts, ignoring formatting-only changes. | Base and candidate comparisons are modeled separately. | CLI computes both comparisons. |
| FR-21 | Any detected drift fails the PR check. | Either baseline or candidate drift fails; aggregate is their OR. | Candidate drift alone controls exit and aggregate status. |
| FR-22/FR-23 | One summary-only comment with counts and workflow/artifact links. | Separate protected reporter; bounded summary data only. | Reporter is isolated and summarizes, but validates candidate-only aggregate drift. |
| FR-24/FR-25 | Provide a unified diff for manual application; retain the patch for five days. | Sanitized patch and five-day artifact are specified. | Patch is generated, but artifact upload is not allowlisted. |
| PAC-FR-01–08 | Traceable Patient API contract; do not infer missing facts or behavior. | Architecture documents the mock/test-fixture boundary and preserves unresolved questions. | Mock fixture contains the documented success operations and schema. |
| NFR 3.5 | Workflow smoke tests and focused unit/security tests are mandatory; broader semantic-drift tests are optional unless approved. | Focused baseline/candidate tests are listed as mandatory, but §14.3 wording conflicts. | Existing tests assert the old baseline-only-pass rule. |

## Patient API requirements and source provenance

Section 11 of [requirements.md](./requirements.md) is present. It contains
PAC-FR-01–08, PAC-AC-01–06, assumptions, and unresolved questions. Its recorded
core contract matches the Patient API content retrieved earlier in this
session:

- OpenAPI 3.1.0.
- `GET /health` with the documented `200 OK` response.
- `GET /patients` with the documented summary, `200 Patient list`, JSON array,
  and `Patient` reference.
- `Patient.patient_id` as integer and `first_name`, `email`, and `phone` as
  strings.

The exact Patient API 4xx/5xx response contracts and patient business
rules/workflows remain unresolved. The requirements also preserve the wording
that standard 4xx/5xx handling “may be required.”

**Source-verification limitation:** Direct Confluence retrieval during this
review redirected to EPAM authentication; the page could not be independently
revalidated in this phase. The no-auth, no-additional-validation, and
no-pagination/filtering/sorting statements were separately user-confirmed in
the earlier requirements work. To avoid overstating source provenance, keep
those clarifications distinguishable from facts explicitly stated by the
Confluence page unless the page itself explicitly makes those assertions.
The authentication wording in §11.4 should also be reconciled with PAC-FR-05,
which states no authentication is the confirmed setting.

## Preservation

The Technical Profile Generator remains an independent application in
`src/doc_sync_capstone/`. No API Documentation Sync design change requires
modifying its implementation, GitHub data retrieval, Markdown generation, or
CLI behavior.

## Proposed changes before implementation

1. Change the drift decision and reporter contract to the approved logical-OR
   rule.
2. Replace the two-job handoff with the approved single-job design and remove
   the raw-spec artifact.
3. Compose configuration so validated non-secret PR run settings cannot
   broaden protected authentication policy or credential destinations.
4. Resolve credential isolation for any job that executes PR-controlled code;
   until then, fail closed and do not grant credentials/OIDC to that job.
5. Upload only explicitly named sanitized artifacts and withhold unsafe or
   misleading patches.
6. Update workflow and CLI tests, including all four baseline/candidate
   outcomes and reporter aggregate validation.
7. Resolve missing-fact blocking semantics and clarify Patient API source
   provenance before implementation.
8. Preserve `src/doc_sync_capstone/` unchanged.

This review authorizes documentation of the design review only. It does not
authorize implementation, workflow or test changes, or changes to the approved
requirements or architecture.

---

# Design Review Addendum (2026-12-23) — APPROVED

- **Scope:** Review the approved architecture (including addendum A1–A9) against
  `docs/requirements.md` (§1–15) and the **current** code, workflows and tests.
- **Evidence:** code read in `src/api_doc_sync/` and
  `src/doc_sync_capstone/profile.py`; `.github/workflows/*.yml`; the unit suite
  run on 2026-12-23 (`python -m unittest discover -s tests`: **176 tests, OK**).
  Coverage of each requirement by those tests was **not** audited.
- **Changes made:** this document and `docs/architecture.md` (§A5, A8, A10).
  No code, workflow, test, or requirements file was changed.
- **Approval status:** approved by the user in chat on 2026-12-23, including
  decisions D1–D4 and requirement amendments FR-37 to FR-39 (applied to
  `docs/requirements.md` §13.2).

## R1. Status of the 2026-12-07 findings (re-verified against current code)

The 2026-12-07 review described the repository as it then was. Current state:

| Finding | Status now | Evidence |
|---|---|---|
| DR-01 baseline-only drift passes | **Resolved** | `cli.py`: `has_drift = baseline_has_drift or candidate_has_drift`; `exit_code = 1` on drift |
| DR-02 raw OpenAPI uploaded | **Resolved for the workflow** | `api-doc-sync.yml` uploads only `build/api-doc-sync-report.json` and `build/docs-api.patch` |
| DR-03 two-job workflow | **Resolved** | one job `api-doc-sync` |
| DR-04 config sources | **Partly resolved** | `--config` (PR) and `--protected-config` (base) both passed; precedence tests not audited |
| DR-05 auth not operational | **Open (by design)** | the workflow supplies no secrets/OIDC; credentialed modes remain unusable in CI |
| DR-06 reporter candidate-only | **Resolved** | reporter requires `has_drift === baseline \|\| candidate` |
| DR-07 allowlist / unsafe patch | **Partly resolved** | named files uploaded; patch withholding exists but is silent (see DR-12) |
| DR-08 credential isolation | **Open** | unchanged; keep fail-closed, no secrets or `id-token` to the PR job |
| DR-09 missing-fact semantics | **Decided** (D1 below) | |
| DR-10 test-requirement wording | **Open** | architecture §9.2 vs §9.5 wording not re-checked |

## R2. New findings

Severity: High = requirement not met; Medium = requirement partly met or doc
wrong; Low = hygiene.

### DR-11 — Baseline change detail missing from the report (Medium)

FR-28 requires added/removed/modified reporting for paths, operations,
schemas, and schema fields. `drift._compare_details` produces all twelve
categories, but `cli.run` copies `changes` only from the **candidate**
comparison. Baseline drift (which now fails the check) therefore reports no
detail. The reporter comment shows only the count of changed fact groups, while
FR-22 requires counts for paths, schemas, and missing facts.
**Mitigation / decision D2.**

### DR-12 — Unsafe patch is withheld silently; `patch_path` is meaningless (Medium)

`github_report.write_safe_patch_text` returns `""` when the patch is unsafe.
`cli.run` sets `patch_path` to a file inside a `TemporaryDirectory` that is
deleted on return, so the report holds a stale runner path. `cli.main` then
writes the patch separately. The reporter always links the `api-doc-sync-report`
artifact as the "Suggested patch" regardless of whether a patch exists, and
never states that a patch was withheld, contrary to architecture §6.5/§6.6.
**Mitigation / decision D3.**

### DR-13 — Architecture A5 misstates how FR-31 is enforced (Medium, doc defect)

A5/A7 say `drift.load_baseline` enforces a missing baseline. It is not called in
production code (only in tests). In practice `cli.run` reads the baseline
itself: a **missing** baseline sets `missing_baseline` and exits 1 with no
stderr message (the reporter titles it "baseline missing"); an **invalid**
baseline raises `ParseError` via `detect_drift` and prints a coded message.
AC-S3 expects a clear "baseline is missing" message from the CLI.
**Mitigation:** correct the architecture (done, A10) and, at implementation,
print an explicit stderr message for the missing case or call `load_baseline`.

### DR-14 — Required guard hooks and `settings.json` are absent (High for process) — **RESOLVED 2026-12-23**

`CLAUDE.md` and `docs/SDLC-GUIDE.md` state that guard hooks
(`guard_bash.py`, `guard_write.py`, `run_tests.py`) are wired in
`.claude/settings.json`. Neither `.claude/hooks/` nor `.claude/settings.json`
exists. The pipeline rules (no commit/push without approval, no secrets on the
command line) are therefore enforced only by instruction, not mechanically.
**Mitigation:** `Open Question` — create the hooks (separate approved task) or
correct `CLAUDE.md`/the guide. Not decided.

### DR-15 — Dead/legacy module and stale architecture text (Low)

`fetch_artifact.py` is imported nowhere in `src/`, `tests/`, or workflows.
Architecture §3.2, §3.4, §4 still describe the superseded two-job design.
`.claude/commands/*.md` still carry Copilot front matter (`mode: agent`).
**Mitigation:** mark §3/§4 as historical (done, A10); removing
`fetch_artifact.py` is a separate approved change (`Open Question`).

### DR-16 — Technical Profile has no cap on files read (Low, accepted risk)

`collect_profile` reads every `README.md`, `package.json`, `requirements.txt`,
and `pom.xml` in the tree. A monorepo can exhaust the unauthenticated GitHub
rate limit (60 requests/hour) and fail explicitly per TP-FR-12. Failure is safe
(no partial output). **Decision D4:** accepted risk, no change.

### DR-17 — Reporter trust is by artifact name only (Low)

The reporter validates the report schema and bounds, and does not execute PR
code. The patch link points to the combined artifact, which also contains the
JSON report. Acceptable under the stated limitation that the PR-visible build
workflow is not a fully trusted boundary (README, FR-34). No change proposed.

## R3. Review by criterion

| Criterion | Result |
|---|---|
| Correctness | Drift OR-rule, exit codes, and reporter contract consistent. Gaps: DR-11, DR-13 |
| Security | Secrets never reach the PR job (no secrets supplied); `pull_request` only; reporter isolated. Open: DR-08, DR-14 |
| Failure handling | Sync and Profile fail explicitly as designed. Gaps: silent patch withhold (DR-12), silent missing-baseline (DR-13) |
| Scope | Two apps remain independent; no new components. Profile stays baseline-only |
| Resource limits | Sync limits per FR-12/§3.1 designed; Profile 1 MB and 15 s present; no file-count cap (DR-16). Limits tests not audited |
| Testability | 176 tests pass. Gap: no test yet asserts DR-11/DR-12 behavior; per-requirement coverage not audited |

## R4. Agreed decisions (user, 2026-12-23)

- **D1 — Missing facts are blocking.** A missing (`Not Found`) fact fails the
  check, as the CLI does today. Traceability: this is **not** stated in
  FR-14/FR-22; a requirements amendment is proposed below and needs approval.
- **D2 — Report both comparisons.** The JSON report carries baseline and
  candidate change detail; the PR comment shows bounded added/removed/modified
  **counts** per category (no names, no spec content).
- **D3 — Patch status field.** Replace `patch_path` with a bounded
  `patch_status` (`published` / `withheld_unsafe` / `not_applicable`). The
  reporter states the reason and omits the patch link when withheld.
- **D4 — Technical Profile file cap:** accepted risk; no behavior change.

## R5. Requirement amendments (approved 2026-12-23; applied to requirements §13.2)

- **FR-37 (from D1):** A missing (`Not Found`) fact in the generated
  documentation fails the pull-request check.
- **FR-38 (from D2):** The JSON report contains baseline and candidate
  added/removed/modified detail; the PR comment contains only counts.
- **FR-39 (from D3):** The report states the patch status; a withheld patch is
  explained and not linked.
- **AC-S3 refinement (DR-13):** a missing baseline prints an explicit message.

## R6. Risks and mitigations

| Risk | Mitigation |
|---|---|
| PR-controlled code shares a runner with the sync engine | No secrets/OIDC to the job; fail closed; protected reporter (DR-08) |
| Reviewer misled by a missing/withheld patch | `patch_status` (D3) |
| Baseline-only drift hard to diagnose | Baseline detail in report (D2) |
| Process guards advertised but not installed | DR-14 decision needed |
| GitHub rate limit on large repos | Fail explicitly (TP-FR-12); accepted (D4) |

## R7. Open Questions

- **OQ-5:** DR-14 — create `.claude/hooks/` and `settings.json`, or amend the docs? **Resolved 2026-12-23 (user request, PR on `feature/capstone-rubric-gaps`):** the hooks were created; see `docs/code-review.md` CR-9 and `docs/verification.md` section N.
- **OQ-6:** DR-15 — remove `fetch_artifact.py` (unused) at implementation?
- **OQ-7:** Canonical artifact filename (`api-doc-sync-report.json` in code vs
  `api-doc-sync-summary.json` in architecture §6.5).
- Carried from requirements: OQ-1 (Patient API 4xx/5xx), OQ-3 (profile default
  path), OQ-4 (comment update condition).

## R8. Authorization

This addendum authorizes documentation only. The design, including R4/R5, is
approved. Implementation begins only when the user runs `/implementation-plan`
and `/implement` and approves each step.
