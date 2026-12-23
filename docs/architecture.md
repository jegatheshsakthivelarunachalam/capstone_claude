# Architecture: Automated API Documentation Sync

## 1. Purpose and scope

This document defines the architecture for the Automated API Documentation Sync capstone and its relationship to the approved requirements in [requirements.md](./requirements.md).

The system runs during pull requests. It starts the application, retrieves its live OpenAPI document, generates candidate `docs/api.md`, compares API facts with both the base-commit documentation and the PR candidate documentation, and reports drift for manual remediation.

The system:

- Runs in GitHub Actions on the approved Windows runner.
- Uses PR configuration for non-secret application/run settings.
- Uses protected base-branch configuration for authentication policy, secret mappings, and credential-eligible destinations.
- Supports OpenAPI 3.0 and 3.1 in JSON and YAML.
- Keeps raw OpenAPI response content in temporary runner storage only.
- Produces a sanitized summary and, only when safe, a unified-diff patch.
- Uses a protected `workflow_run` reporter for summary-only PR comments.
- Does not commit or push generated documentation automatically.

The repository also contains an independent Technical Profile Generator. It remains outside the API Documentation Sync execution path.

The Patient API is the concrete contract documented and checked by this
workflow; this does not establish a production Patient API service in this
repository. The independent Technical Profile Generator remains in
`src/doc_sync_capstone/`.

1. Separate PR application execution from credential handling and protected reporting.
2. Allow PR configuration to supply non-secret run settings needed to start and inspect the PR application.
3. Use protected base-branch configuration to control authentication policy, secret mappings, and destinations eligible for credential-bearing requests.
4. Never pass credentials to PR-controlled application processes or startup commands.
5. Never allow a PR-provided URL to receive credentials unless it is independently validated against the protected credential-eligible destination policy.
6. Keep raw OpenAPI response bodies in temporary runner storage only.
7. Upload only explicitly named, sanitized artifacts.
8. Treat either baseline drift or candidate drift as a failing drift result.
9. Set aggregate `has_drift` to the logical OR of baseline and candidate drift.
10. Do not infer API behavior that is not documented in an approved source.
11. Preserve the independent Technical Profile Generator.
12. Require human approval before expanding scope or changing approved requirements.

## 3. Current implementation

### 3.1 Repository components

The repository contains two independent Python applications:

- **API Documentation Sync** — `src/api_doc_sync/`: configuration loading, application lifecycle, OpenAPI retrieval and parsing, fact extraction, local reference resolution, Markdown generation, drift detection, and report/patch generation.
- **Technical Profile Generator** — `src/doc_sync_capstone/`: retrieves public GitHub repository information and renders a technical profile as Markdown.

The Technical Profile Generator is not part of the API Documentation Sync workflow and must remain independently usable.

### 3.2 Current GitHub Actions workflow

The current `.github/workflows/api-doc-sync.yml` uses two jobs.

**Job 1: `fetch-openapi`**

- Checks out the trusted API sync engine.
- Checks out the pull-request application.
- Installs dependencies and the trusted engine.
- Reads `.github/doc-sync.yml` from the PR application checkout.
- Starts the pull-request application.
- Fetches the configured OpenAPI document.
- Writes the raw response to `build/openapi.json`.
- Uploads it as the `openapi-spec` artifact.

**Job 2: `analyze-docs`**

- Checks out the trusted engine, PR base documentation, and PR documentation.
- Downloads the `openapi-spec` artifact.
- Generates candidate documentation and compares it with the baseline.
- Creates a report and patch.
- Uploads the complete `build/` directory as `api-doc-sync-report`.

The current design transfers raw OpenAPI content between jobs and may include it in the second artifact. This must change to meet FR-18.

### 3.3 Current reporting workflow

`.github/workflows/api-doc-sync-report.yml` runs on `workflow_run`. It uses the protected default-branch workflow definition, downloads the report artifact, validates its structure and bounded values, and creates or updates a summary-only pull-request comment.

The current reporter validates `has_drift` against candidate drift. That is a current-state implementation detail, not the target reporting contract. The target contract must use aggregate drift as defined in Section 6.5.

### 3.4 Current configuration behavior

The current fetch job reads `.github/doc-sync.yml` from the PR checkout, while the analysis job reads configuration from its trusted checkout. This creates inconsistent configuration sources and does not yet separate ordinary run settings from protected authentication policy.

### 3.5 Current mock application

`tests/integration/mock_app.py` is a test/demo fixture. It provides `GET /health`, `GET /patients`, and a `Patient` schema with `patient_id` (integer), `first_name` (string), `email` (string), and `phone` (string). The fixture uses OpenAPI 3.1.0.

The mock is not an independently deployed production Patient API. Its purpose is to support local integration and demonstration of documentation synchronization.

## 4. Identified implementation gaps

1. **Configuration trust separation:** PR configuration currently controls more than non-secret run settings. The implementation must distinguish PR-supplied runtime settings from protected authentication policy and credential-eligible destinations.
2. **Raw OpenAPI artifact:** The current workflow uploads raw OpenAPI content and then uploads the complete build directory. Both behaviors must be removed.
3. **Two-job transfer:** Fetch and analysis currently run in separate jobs, requiring raw OpenAPI transfer. The target uses one job.
4. **Aggregate drift contract:** The current reporter equates `has_drift` with candidate drift. The target requires `baseline_has_drift || candidate_has_drift`.
5. **Credential path:** Authentication modes exist in configuration, but the current fetch path does not establish the approved trusted destination and credential boundary end-to-end.
6. **Patch safety:** The workflow must not upload a patch that contains secrets, raw response content, or misleading/incomplete generated output.
7. **Mock trigger:** `tests/integration/mock_app.py` is an additional trigger and must remain in the workflow path filters.
8. **Patient contract traceability:** The Patient API requirements are approved and source-attributed in `docs/requirements.md` §11, with source Confluence page ID `3024974607`. The test fixture remains distinct from a deployed service.

## 5. Trust boundaries and configuration model

### 5.1 PR-supplied non-secret run settings

The PR version of `.github/doc-sync.yml` may provide non-secret settings needed to start and inspect the PR application, such as:

- `startup_command`;
- shell selection;
- `health_check_url`;
- local or otherwise non-credentialed `openapi_url`;
- `output_path`;
- non-secret environment overrides.

These settings are treated as untrusted input. They are validated and constrained before use. The application is PR-controlled code and must run with minimum permissions.

A PR-provided endpoint may be used for an unauthenticated fetch only under the workflow's URL and network safety rules. It must not automatically become eligible for credentials.

### 5.2 Protected base-branch security policy

The protected base-branch configuration is authoritative for:

- allowed authentication modes;
- authentication secret-name mappings;
- credential source policy (GitHub Actions secrets or OIDC);
- approved hosts, endpoint patterns, or destinations eligible for credential-bearing requests;
- security constraints on environment overrides and credential use.

PR configuration cannot add a credential, change a secret mapping, enable a disallowed authentication mode, or expand the credential-eligible destination policy.

When a PR-provided endpoint is used with credentials, the endpoint must first match the protected destination policy. If it does not match, the workflow fails closed without sending credentials.

### 5.3 Credential isolation

- Credentials are never passed to the PR startup command or application process.
- Credentials are not passed through command-line arguments.
- Credential values are supplied only to the trusted fetch component through the approved GitHub Actions secret/OIDC mechanism.
- Authentication headers and values remain in request memory and are not logged or written to artifacts.
- Raw response bodies and authorization headers are excluded from logs, Markdown, comments, patches, and artifacts.
- If the workflow cannot establish the trusted destination and credential source, the credential-bearing request is not made.

The local Patient mock uses no authentication. No credentials are needed to run the mock demo.

### 5.4 Fork pull requests and reporting permissions

The build workflow uses the `pull_request` event and does not use `pull_request_target` to execute untrusted PR code. Fork PRs do not receive repository secrets. An authenticated mode that requires unavailable credentials fails with a sanitized error; it must not silently downgrade to an unauthenticated request.

PR comment write permissions remain isolated in the protected `workflow_run` reporter. The reporter does not check out or execute PR code. It downloads only the named sanitized summary artifact, validates it, and uses bounded status/count fields and GitHub-generated links.

## 6. Proposed target architecture

### 6.1 High-level workflow

The target workflow uses one build job for application startup, OpenAPI retrieval, validation, documentation generation, drift analysis, and artifact creation.

```mermaid
flowchart TD
    PR[Pull Request] --> FILTER[Approved Path Filters]
    FILTER --> TRUSTED[Load Protected Security Policy]
    FILTER --> PRCFG[Load PR Non-secret Run Settings]
    TRUSTED --> VALIDATE[Validate Settings and Credential Boundary]
    PRCFG --> VALIDATE
    VALIDATE --> START[Start PR Application]
    START --> READY[Readiness Check]
    READY --> FETCH[Trusted OpenAPI Fetch Component]
    FETCH --> VALIDATEAPI[Validate and Parse OpenAPI]
    VALIDATEAPI --> EXTRACT[Extract Supported API Facts]
    EXTRACT --> GENERATE[Generate Candidate Markdown]
    GENERATE --> COMPARE[Compare Baseline and Candidate]
    COMPARE --> RESULT[Aggregate Drift Result]
    RESULT --> SANITIZE[Sanitize Summary and Safe Patch]
    SANITIZE --> ARTIFACT[Upload Named Artifacts]
    RESULT --> CHECK[Required PR Check]
    ARTIFACT --> REPORTER[Protected workflow_run Reporter]
    REPORTER --> COMMENT[Summary-only PR Comment]
```

The raw OpenAPI response is consumed inside the build job and is not transferred to another job. The protected reporter receives only the explicitly named sanitized summary artifact and links to the patch artifact when one is safely produced.

### 6.2 Single-job fetch and analysis

The target `api-doc-sync.yml` uses one build job. That job:

1. Loads protected base-branch security policy.
2. Loads PR non-secret run settings.
3. Validates the configuration merge and endpoint/credential boundary.
4. Checks out the trusted sync engine and PR application into separate directories.
5. Retrieves the PR base documentation baseline.
6. Installs trusted dependencies.
7. Starts the PR application using the validated PR run settings.
8. Polls the configured health endpoint or OpenAPI endpoint for up to five minutes.
9. Fetches the OpenAPI document through the trusted fetch component.
10. Validates and parses the response.
11. Extracts supported API facts and resolves local references.
12. Generates candidate Markdown.
13. Compares both base-commit documentation and PR candidate documentation against the live API facts.
14. Generates the aggregate result and sanitized summary.
15. Generates a patch only if it passes the patch-safety checks.
16. Stops the application and cleans temporary resources.
17. Uploads only the explicitly named, approved artifacts.

The raw OpenAPI response remains in temporary runner storage. It is not uploaded, copied into the reporting directory, or included in a general-purpose build-directory artifact. Temporary raw data is cleaned on success and failure paths.

### 6.3 OpenAPI processing

The processing pipeline preserves the approved requirements:

- OpenAPI 3.0 and 3.1.
- JSON and YAML.
- Absolute HTTP(S) OpenAPI URLs.
- 180 seconds per HTTP attempt.
- Four total attempts: one initial request and three retries.
- Fixed one-second retry interval.
- Maximum raw document size of 10 MB.
- Maximum 500 paths and 500 schemas.
- Local `$ref` resolution only, up to depth 6.
- External `$ref` values marked `Not Found`; no external reference fetch.
- Maximum generated Markdown size of 5 MB and 50,000 lines.
- Five-minute application startup/readiness limit.

The generator preserves declared OpenAPI source order. Supported facts include endpoint paths and methods, request parameters and headers, request bodies and schemas, response status codes and schemas, and schema properties/types. Missing or unresolved facts are represented as `Not Found`; they are not inferred.

### 6.4 Baseline and candidate comparisons

The workflow performs two distinct comparisons against the live API fact model:

- **Baseline drift:** whether the committed documentation at the PR base commit differs from the live API.
- **Candidate drift:** whether the documentation candidate in the PR differs from the live API.

Both values are reported separately. Either one is sufficient to fail the drift check.

| Baseline drift | Candidate drift | Aggregate `has_drift` | Drift check |
|---|---|---|---|
| false | false | false | Pass |
| true | false | true | Fail |
| false | true | true | Fail |
| true | true | true | Fail |

The aggregate contract is:

```python
has_drift = baseline_has_drift or candidate_has_drift
```

The workflow exit status and required drift check use aggregate `has_drift`. The reporter must preserve both component flags and must not replace the aggregate with candidate-only drift.

A missing baseline or candidate is reported as a separate validation condition and fails according to the approved requirements. It must not be silently interpreted as a clean comparison.

### 6.5 Sanitized summary and patch safety

The workflow does not upload raw OpenAPI content or the complete `build/` directory.

The artifact allowlist is explicit:

- `api-doc-sync-summary.json`
- `docs-api.patch`, only when the patch is safe to publish.

The summary contains only fields required for reporting, including:

- `baseline_has_drift`;
- `candidate_has_drift`;
- aggregate `has_drift`;
- baseline/candidate missing or validation status where applicable;
- bounded path, schema, and missing-fact counts;
- sanitized drift category/count information;
- safe workflow and artifact references.

The summary must not contain credentials, authorization headers, raw response bodies, startup-command secret values, or unrestricted endpoint response content.

The patch is generated from candidate and baseline documentation only after sanitization and safety validation. The patch must be withheld if it contains secret-like values, raw response content, unsafe Markdown/HTML payloads, incomplete output, or other content that could mislead a reviewer. The workflow must not upload an unsafe patch merely to satisfy the artifact expectation. Instead, it uploads the sanitized summary with a clear patch-unavailable reason and fails the check as appropriate.

Artifacts are uploaded by exact filename, not by uploading the whole build directory. The suggested patch retention is five days. The reporter validates the summary schema, size, types, allowed fields, and count ranges before use.

### 6.6 Protected PR reporting

The existing `api-doc-sync-report.yml` remains a separate `workflow_run` reporter. It must:

- run from the protected default branch;
- never check out or execute PR-controlled code;
- download only the named sanitized summary artifact;
- validate the artifact before processing;
- preserve `baseline_has_drift` and `candidate_has_drift`;
- validate aggregate `has_drift` as the logical OR of those two flags;
- use only bounded status and count fields;
- create or update one summary-only PR comment;
- include workflow-run and suggested-patch links only when the patch artifact exists and passed safety validation;
- state when a patch was withheld and why, without exposing sensitive content.

The reporter's write permissions remain isolated from the PR build job. It is informational and does not replace the required PR check.

### 6.7 Workflow triggers

The workflow retains the FR-4 pull-request path filters:

- `src/**`
- `app/**`
- `openapi/**`
- `docs/api.md`
- `.github/doc-sync.yml`
- `package.json`
- `pom.xml`
- `requirements.txt`

Changes to either API Documentation Sync workflow also trigger validation:

- `.github/workflows/api-doc-sync.yml`
- `.github/workflows/api-doc-sync-report.yml`
- `tests/integration/mock_app.py` (additional trigger)

The following remains an explicit additional trigger:

- `tests/integration/mock_app.py`

This additional trigger is retained because changes to the test fixture can change the OpenAPI document used in integration and demo execution.

### 6.8 Application lifecycle

The lifecycle component starts the configured PR application using the validated startup command and shell, polls readiness for up to five minutes, and uses the health-check URL when configured. Otherwise, it polls the configured OpenAPI URL.

It terminates the application process and child processes and cleans temporary resources on both success and failure. The application executes with minimum required permissions. Credentials are never passed to the application process.

### 6.9 Patient API requirements and fixture boundary

The Patient API contract is documented in the approved `docs/requirements.md` §11 and is source-attributed to Confluence page ID `3024974607`.

The approved contract and fixture include:

- OpenAPI 3.1.0.
- `GET /health`.
- `GET /patients`.
- `Patient.patient_id`: integer.
- `Patient.first_name`: string.
- `Patient.email`: string.
- `Patient.phone`: string.
- No authentication for the mock API.
- No approved pagination, filtering, or sorting behavior.

The test mock in `tests/integration/mock_app.py` is used to exercise this contract in local integration and demo workflows. It is not evidence that a production Patient API has been deployed.

The requirements state that standard 4xx/5xx handling **may be required**. This remains conditional. Exact status codes, response schemas, response bodies, patient business rules, and workflow behavior are unresolved and must not be invented.

### 6.10 Technical Profile Generator boundary

`src/doc_sync_capstone/` remains an independent application. The API Documentation Sync workflow does not change its execution behavior, GitHub data retrieval, Markdown generation, runtime, or configuration. Changes to the Technical Profile Generator require separate approved scope.

## 7. Configuration contract

The effective configuration is composed from two sources with different authority.

| Configuration area | PR configuration | Protected base configuration |
|---|---|---|
| Startup command and shell | May provide non-secret run settings; validated before execution | May impose security constraints |
| Health-check URL and local OpenAPI URL | May provide non-secret run settings; validated before use | Defines credential-eligible destination policy |
| Output path | May provide a non-secret run setting within approved repository boundaries | May impose permitted output constraints |
| Environment overrides | Non-secret values only | Defines allowed override policy and precedence |
| Authentication mode | Cannot enable or broaden authentication policy | Authoritative policy |
| Secret-name mappings | Cannot define or replace mappings | Authoritative mapping |
| Credential values | Never permitted | Supplied at runtime from approved secrets/OIDC |
| Credential-eligible hosts/destinations | Cannot add or broaden | Authoritative allowlist/policy |

No configuration key may contain a credential value. Configuration precedence must be deterministic and tested. A PR-provided setting that conflicts with protected security policy is rejected rather than silently accepted.

## 8. Failure handling

The workflow fails clearly and safely for application startup failure, readiness timeout, an invalid or disallowed credential-bearing destination, unavailable required credentials, HTTP timeout or exhausted retries, malformed JSON/YAML, unsupported OpenAPI version, unsafe document/resource limits, invalid reference resolution, either baseline or candidate drift, missing required documentation, report generation failure, unsafe patch content, or required artifact upload failure.

If patch generation or sanitization is unsafe, the patch is withheld. The sanitized summary explains that no patch was published. Credentials and raw response bodies must never appear in failure messages.

## 9. Testing architecture

### 9.1 Mandatory unit and component tests

Tests cover:

- PR non-secret configuration loading and validation;
- protected authentication policy and secret mapping enforcement;
- configuration precedence and rejected attempts to override protected policy;
- credential-eligible destination matching;
- proof that credentials are not passed to the PR application process;
- startup, readiness, timeout, and cleanup;
- OpenAPI 3.0/3.1 JSON/YAML parsing;
- local, external, circular, and excessive-depth `$ref` behavior;
- endpoint paths, methods, parameters, headers, request bodies, responses, and schemas;
- `Not Found` handling;
- Markdown generation, source order, and escaping;
- all approved resource limits;
- baseline and candidate semantic comparisons;
- aggregate drift calculation;
- sanitized summary schema and bounded values;
- patch sanitization, patch withholding, and artifact allowlist;
- secret redaction.

### 9.2 Mandatory drift decision tests

The architecture requires focused tests for all four comparison outcomes:

1. No baseline drift and no candidate drift: aggregate false; drift check passes.
2. Baseline drift only: aggregate true; drift check fails.
3. Candidate drift only: aggregate true; drift check fails.
4. Both baseline and candidate drift: aggregate true; drift check fails.

Tests also verify that the reporter rejects an aggregate `has_drift` value that does not equal `baseline_has_drift || candidate_has_drift`.

### 9.3 Mandatory GitHub Actions smoke tests

The workflow smoke test verifies:

- FR-4 path filters and the additional mock trigger;
- Windows runner selection;
- one-job fetch and analysis structure;
- trusted security policy and PR non-secret configuration separation;
- no credential exposure to PR application code;
- application startup and cleanup;
- local unauthenticated OpenAPI fetch;
- both baseline and candidate drift failure behavior;
- sanitized summary and safe-patch artifact behavior;
- protected reporter summary comment behavior.

### 9.4 Mandatory security tests

- credentials cannot appear in Markdown, logs, comments, diffs, summaries, or patches;
- authorization headers and raw response bodies are excluded from artifacts;
- external `$ref` resolution performs no network call;
- cyclic/deep `$ref` resolution terminates;
- unsafe patch content is withheld;
- only allowlisted artifact files are uploaded;
- temporary raw OpenAPI files are cleaned;
- fork PR execution has no repository secret or write permission.

## 10. Requirements traceability

| Requirement | Architecture component | Trace evidence |
|---|---|---|
| FR-1 | Configuration loader | Reads required startup command, absolute URL, and output path |
| FR-2 | Configuration loader | Environment overrides with protected policy constraints |
| FR-3 | Application lifecycle | Configurable shell |
| FR-4 | GitHub Actions workflow | Approved PR paths, workflow paths, and additional mock trigger |
| FR-5 | Application lifecycle | Windows runner and five-minute startup/readiness limit |
| FR-6 | Application lifecycle | Health URL or OpenAPI readiness |
| FR-7 | OpenAPI fetcher | Absolute URL only |
| FR-8 | OpenAPI validator | JSON and YAML |
| FR-9 | OpenAPI validator | OpenAPI 3.0/3.1 |
| FR-10 | Authentication adapter | Approved no-auth, Bearer, Basic, API-key, and OAuth2 modes |
| FR-11 | Protected security policy | Protected secret-name mapping and runtime secret/OIDC values |
| FR-12 | OpenAPI fetcher | 180 seconds, four attempts, fixed one-second delay |
| FR-13 | Extractor and Markdown generator | Approved endpoint/request/response fact groups |
| FR-14 | Extractor and renderer | `Not Found` for missing/unresolved facts |
| FR-15 | Local reference resolver | Local-only, depth 6, external references not fetched |
| FR-16 | Validator | Fail closed for unsafe documents; mark invalid sections |
| FR-17 | Markdown generator | Declared OpenAPI source order |
| FR-18 | Security/artifact boundary | No credentials, raw response bodies, or startup secret values in outputs |
| FR-19 | Drift engine | Compare generated facts with committed documentation baseline |
| FR-20 | Drift engine | Semantic API fact comparison |
| FR-21 | Drift decision | Either baseline or candidate drift fails; aggregate OR |
| FR-22 | Protected reporter | One summary-only bot comment |
| FR-23 | Protected reporter | Workflow and safe patch artifact links |
| FR-24 | Patch generator | Unified diff for manual application, withheld if unsafe |
| FR-25 | Artifact upload | Five-day suggested-patch retention |
| FR-26 | Workflow permissions | Read-only build boundary and protected reporting permissions |

## 11. Numeric limit verification

| Limit | Source | Handling |
|---|---|---|
| 10 MB raw OpenAPI | Requirements NFR | Hard fetch/parser limit; raw response is temporary only |
| 500 paths | Requirements NFR | Reject the 501st path |
| 500 schemas | Requirements NFR | Reject the 501st schema |
| Local `$ref` depth 6 | Requirements NFR | Maximum resolver depth |
| 5 MB Markdown | Requirements NFR | Hard renderer limit |
| 50,000 Markdown lines | Requirements NFR | Hard renderer limit |
| Five-minute startup | Requirements NFR | Hard readiness deadline |
| 180 seconds/request | FR-12 | Fetch timeout |
| Four total attempts | FR-12 | Initial request plus three retries |
| One-second retry delay | FR-12 | Fixed delay |
| Five-day patch retention | FR-25 | Artifact retention setting |

## 12. Unresolved requirements and boundaries

1. **Conditional HTTP error handling:** Standard 4xx/5xx handling may be required. Exact status codes, response schemas, response bodies, and retry/business behavior are not specified and remain unresolved.
2. **Patient business workflows:** Patient-specific business rules and workflows are not defined. Pagination, filtering, and sorting are not approved features.
3. **Credential provider details:** Authentication modes and secret mappings are supported by requirements, but concrete provider endpoints, OIDC audience/subject values, and approved credential-eligible destinations must be configured and security-reviewed before use.
4. **Fork PR credentials:** Fork PRs cannot receive repository secrets. Credentialed integration is therefore unavailable to fork PRs unless a separately approved secure design is provided.
5. **Patch availability:** A patch is not published when safety validation fails. The summary must explain the withheld patch without exposing sensitive data.
6. **Operational protections:** Branch protection must require the API Documentation Sync check, and workflow changes require maintainer review.
7. **No automatic documentation publication:** Candidate Markdown and patches remain review artifacts. The workflow does not commit, push, or merge documentation.

## 13. Acceptance criteria for the target architecture

1. The workflow performs fetch and analysis in one build job.
2. PR configuration may supply validated non-secret run settings.
3. Protected base configuration controls authentication policy, secret mappings, and credential-eligible destinations.
4. Credentials never reach PR application processes.
5. The Patient mock runs without credentials.
6. Raw OpenAPI content remains in temporary runner storage and is never uploaded.
7. Only explicitly named sanitized artifacts are uploaded.
8. An unsafe or misleading patch is withheld and reported.
9. Baseline and candidate drift are reported separately.
10. Either baseline or candidate drift fails the drift check.
11. Aggregate `has_drift` equals `baseline_has_drift || candidate_has_drift`.
12. The protected reporter validates and reports the aggregate result correctly.
13. FR-4 paths, workflow paths, and the additional mock trigger are retained.
14. Patient API requirements remain traceable to Confluence page `3024974607`, while the test fixture is distinguished from a deployed production service.
15. The conditional “may be required” 4xx/5xx wording and unresolved details are preserved.
16. Mandatory unit, security, workflow smoke, and four-case drift decision tests pass.
17. The Technical Profile Generator remains independent and unchanged.

## 14. Implementation boundary

This architecture document records the approved target design. It does not itself authorize implementation changes to workflows, Python modules, tests, requirements, configuration, or the Technical Profile Generator. Such changes require their own approved implementation scope.

---

# Addendum (2026-12-23) — APPROVED

Sections 1–14 above are preserved unchanged. This addendum covers requirements
FR-27 to FR-36 and TP-FR/TP-NFR (`docs/requirements.md` §13–15, approved
2026-12-23). It was approved by the user in chat on 2026-12-23. It
authorizes no implementation.

## A1. Recommendation: simplest architecture

Keep the two independent Python applications and the existing three workflows.
Do not add services, queues, databases, or new packages.

- **API Documentation Sync** stays a single CLI pipeline
  (`config → lifecycle → fetch/parse → extract → markdown → drift → report`)
  run in one build job, with the protected `workflow_run` reporter separate.
  Most of FR-27 to FR-36 is already covered by existing modules; the work is
  verification and closing gaps (A5), not new components.
- **Technical Profile Generator** stays one module (`profile.py`), baseline
  only. No new components (TP-NFR-04).

Rejected alternatives: merging the two apps into one package or sharing
redaction code (couples approved-independent apps); a service/API for the
profile generator (no requirement); adding a database or cache (no requirement).

## A2. Components and responsibilities

### A2.1 API Documentation Sync (`src/api_doc_sync/`)

| Module | Responsibility | Requirements |
|---|---|---|
| `config.py` | Load PR run settings and protected policy; deterministic precedence | FR-1, 2, 11, 34, 36 |
| `lifecycle.py` | Start app, readiness poll (5 min), terminate process tree, cleanup | FR-3, 5, 6 |
| `openapi.py` | Fetch (180 s, 4 attempts, 1 s delay), size/path/schema limits, JSON/YAML parse, local `$ref` (depth 6), fact extraction | FR-7 to 9, 12 to 16, 33 |
| `model.py` | Canonical API model and embedded baseline metadata (de)serialization | FR-27 |
| `markdown.py` | Ordered, escaped, byte-stable Markdown; Markdown size/line limits | FR-13, 14, 17 |
| `drift.py` | Baseline load (missing/invalid → `ParseError`), semantic comparison, added/removed/modified for paths, operations, schemas, schema fields | FR-19 to 21, 27, 28, 31 |
| `github_report.py` | Unified diff, safe-patch check, summary/PR-comment text, JSON report writer | FR-22 to 24, 29, 30 |
| `security.py` | Redaction of text, URLs, headers, metadata; safe temp directory | FR-18, 36 |
| `errors.py` | Typed, sanitized errors mapped to nonzero exit | FR-16, 31 |
| `cli.py` | Orchestration; `--config`, `--protected-config`, `--app-root`, `--baseline-root`, `--report`, `--patch` | FR-29, 30, 32 |
| `.github/workflows/api-doc-sync.yml` | Read-only build job; uploads named report/patch, 5-day retention | FR-4, 25, 26, 35 |
| `.github/workflows/api-doc-sync-report.yml` | Protected `workflow_run` reporter; summary-only comment | FR-22, 23, 35 |

### A2.2 Technical Profile Generator (`src/doc_sync_capstone/profile.py`)

Single module with these responsibilities (all baseline):

| Function group | Responsibility | Requirements |
|---|---|---|
| `parse_github_url` | Strict URL validation | TP-FR-02 |
| `request_json`, `read_github_file` | GitHub REST reads (15 s timeout, 1 MB cap, base64/UTF-8 checks) | TP-FR-03, 12; TP-NFR-02 |
| `readme_summary`, `summarize_package_json`, `summarize_requirements`, `summarize_pom` | Pure parsers; `Not Found` for absent fields; DTD/entity rejection for XML | TP-FR-04 to 07; TP-NFR-03 |
| `redact_secrets`, `markdown_text` | Redaction and Markdown/HTML escaping | TP-NFR-01 |
| `collect_profile`, `render_markdown` | Evidence collection and fixed-section rendering | TP-FR-01, 08 |
| `main` | CLI, overwrite guard (`--force`), exit codes 0/1/2 | TP-FR-09, 12, 13 |

## A3. Technology choices

- Python ≥ 3.10, PyYAML only third-party dependency (existing
  `requirements.txt`). Technical Profile uses the standard library only
  (`urllib`, `json`, `xml.etree`).
- Tests: `unittest`, run with `python -m unittest discover -s tests -v`.
- GitHub Actions on `windows-latest`; `pull_request` (never
  `pull_request_target`) for build; `workflow_run` for reporting.
- Evidence for each choice is the existing code and `requirements.txt`;
  no new technology is proposed.

## A4. Data flow

**API Documentation Sync (PR run):** PR config + protected config → merged,
validated settings → start PR app → readiness → trusted fetch (raw body in
temporary storage only) → parse/limits → extract facts → candidate Markdown →
load committed baseline → compare (baseline and candidate vs live facts) →
sanitized JSON report + safe patch → named artifacts → protected reporter →
one summary-only comment. Nothing is committed or pushed (FR-32).

**Technical Profile:** validated URL → GitHub metadata → languages → default
branch tree (fail if truncated) → read only README/manifests → pure summaries →
redact → render fixed sections → write local file (refuse overwrite without
`--force`). No code from the target repo is executed; no Confluence call.

## A5. Error handling

| Condition | Behavior |
|---|---|
| Sync: startup/readiness timeout, HTTP failure after retries, auth failure, malformed JSON/YAML, limit exceeded, write failure | Sanitized message, nonzero exit (FR-16, §8 above) |
| Sync: missing baseline | `cli.run` sets `missing_baseline`, exit 1; reporter titles it "baseline missing". Explicit CLI stderr message is a **target** (design-review DR-13); `drift.load_baseline` exists but is not called in production code |
| Sync: unreadable or invalid baseline | `ArtifactError` / `ParseError` via `detect_drift` → coded stderr message, exit 1 (FR-31) |
| Sync: unsafe patch | Patch withheld; summary states why (§6.5 above) |
| Profile: HTTP error, timeout, rate limit, bad JSON, truncated tree, file > 1 MB, non-UTF-8, malformed manifest, DTD in `pom.xml` | `RepositoryError`/`ValueError` → stderr message, exit 1, no output file (TP-FR-12) |
| Profile: output exists without `--force` | Exit 2 |
| Profile: write failure | Exit 1 (TP-FR-13) |

## A6. Security boundaries

- **PR code is untrusted.** The sync engine and reporter run from the protected
  default branch; PR code runs only as the started application, without
  credentials (FR-34, FR-36). The PR-visible workflow is **not** claimed to be a
  fully trusted boundary (README limitation retained).
- **Build vs reporting:** build job `contents: read`; comment write permission
  only in the `workflow_run` reporter, which never checks out PR code (FR-35).
- **Secrets:** only environment/secret/OIDC; never argv or startup commands;
  redaction applied to logs, report, Markdown, patch (FR-18, FR-29, FR-36).
- **Profile generator:** reads public GitHub API only, never executes or clones
  repository code, redacts and escapes all free text (TP-FR-10, TP-NFR-01).
- **Independence:** the two apps share no code or runtime path.

## A7. Requirement-to-component traceability (addendum)

| Requirement | Component |
|---|---|
| FR-27, FR-28 | `drift.compare_models`, `model.py` |
| FR-29 | `github_report.write_report_json`, `cli --report` |
| FR-30 | `github_report.build_unified_diff`/`write_patch*`, `cli --patch` |
| FR-31 | `cli.run` baseline read + `drift.detect_drift`/`parse_baseline_markdown` (`load_baseline` unused in production) |
| FR-32 | CLI writes files only; workflow has no commit/push step |
| FR-33 | `openapi.py`, `markdown.py`, `lifecycle.py` limits |
| FR-34, FR-35 | Workflow structure; `config.py` protected policy |
| FR-36 | `config.py`, `security.py`, `lifecycle.py` |
| TP-FR-01 to 13, TP-NFR-01 to 05 | `profile.py` function groups (A2.2) |

## A8. Unresolved choices (`Open Question`)

1. **Stale current-state text (§3.2, §3.4, §4 above).** The live
   `api-doc-sync.yml` already uses one job, passes `--protected-config`, and
   uploads two named files, while §3.2 still describes two jobs and a raw
   `openapi-spec` artifact. `src/api_doc_sync/fetch_artifact.py` still exists.
   `Open Question`: update §3/§4 to match, and is `fetch_artifact.py` dead code
   to be removed (not verified)?
2. **Artifact name vs summary.** §6.5 names `api-doc-sync-summary.json`; the
   workflow uploads `api-doc-sync-report.json`. `Open Question`: which is the
   canonical name?
3. **OQ-4 (requirements):** the exact condition for the "conditional" PR
   comment update is `Not Found`.
4. **OQ-3 (requirements):** default Technical Profile output path
   (`technical-profile.md` in code vs `docs/technical-profile.md` in sample).
5. **OQ-1 (requirements):** Patient API 4xx/5xx, error schemas, business rules
   remain `Not Found`; no design is proposed for them.
6. **Unverified:** whether existing tests cover every FR-27 to FR-36 and
   TP acceptance criterion. Coverage is not claimed; it belongs to
   design-review and verification.

## A9. Addendum approval status

- Sections 1–14: unchanged.
- Addendum A1–A9: **approved by the user in chat on 2026-12-23.** Open
  questions in A8 remain unresolved and are carried forward.
- No production code, tests, workflows, or other documents were changed.

---

## A10. Design-review changes (2026-12-23) — APPROVED

Made because of `docs/design-review.md` addendum R1–R8. They add no
implementation.

1. **Historical text.** Sections 3.2, 3.4, and 4 describe the superseded
   two-job design and are **historical**. Current state: one job `api-doc-sync`,
   `--protected-config`, and named artifacts `api-doc-sync-report.json` and
   `docs-api.patch` (5-day retention). Open: DR-08 (credential isolation),
   OQ-7 (artifact name).
2. **Missing facts are blocking (D1).** Target: any `Not Found` fact fails the
   check. Requirement FR-37.
3. **Report contract (D2).** The JSON report adds baseline change detail
   alongside candidate detail across the twelve added/removed/modified
   categories. The reporter comment shows only bounded counts per category. Requirement
   FR-38.
4. **Patch status (D3).** Report field `patch_path` is replaced by bounded
   `patch_status` (`published`, `withheld_unsafe`, `not_applicable`). The
   reporter explains a withheld patch and links only a published one. The
   reporter's allowed-key list and validation change accordingly. Requirement FR-39.
5. **Technical Profile (D4).** No file-count cap; unauthenticated rate-limit
   exhaustion on large repositories is an accepted risk that fails explicitly.
6. **FR-31 wording** corrected in A5/A7 (DR-13).
7. **Patch base (code-review CR-1, user decision 2026-12-23).** The suggested
   patch diffs the PR's `docs/api.md` against the generated documentation (full
   generated text when the PR has no `docs/api.md`). Sections 6.4 and 6.5 that
   describe a patch against the base-commit documentation are superseded by
   this rule. `run()` computes the patch text once; `main()` writes it.

Approval status: A10 approved by the user in chat on 2026-12-23. FR-37 to
FR-39 are now in `docs/requirements.md` §13.2.
