# Requirements: Automated API Documentation Sync

## Document status

- **Status:** Approved and reconciled.
- **Solution relationship:** The Patient API contract and the API Documentation Sync
  workflow are related parts of one solution. The sync workflow is the
  documentation and pull-request validation mechanism; the Patient API is the
  concrete API contract consumed or documented by that mechanism.

## Source reference

- **Source system:** EPAM Knowledge Base (Confluence)
- **Source page title:** Automated API Documentation Synchronization
- **Source page ID:** `3024974607`
- **Source URL:** https://kb.epam.com/spaces/~jegatheshsakthivel_arunachalam@epam.com/pages/3024974607/Automated+API+Documentation+Synchronization
- **Retrieval date:** 2026-12-07
- **Source version observed:** 1
- **Human approval:** Reconciled requirements approved 2026-12-07.

## 1. Purpose and scope

As a software developer, pull-request changes to application endpoints or
schemas must produce accurate API documentation in `docs/api.md`.

The system will:

- run in GitHub Actions;
- start the application from repository configuration;
- fetch a live OpenAPI document from an absolute URL;
- generate Markdown for a PR review;
- detect documentation drift against the committed `docs/api.md`;
- fail the pull-request check when drift is found;
- publish a summary-only pull-request comment;
- provide a unified-diff suggested-patch artifact.

The system does not push generated documentation automatically, publish to
Confluence, or extract API facts directly from framework source annotations.
Repository-only OpenAPI artifacts are not the primary discovery source.

## 2. Approved functional requirements

- **FR-1 — Configuration:** Read `startup_command`, `openapi_url`, and
  `output_path` from `.github/doc-sync.yml`. The output path for the first
  release is `docs/api.md`.
- **FR-2 — Environment overrides:** Environment variables may override
  repository configuration values.
- **FR-3 — Shell support:** A configurable shell may be selected for each
  startup command. The Windows runner default is configurable PowerShell per
  command.
- **FR-4 — Trigger:** Run for pull requests when changed-file globs match:
  `src/**`, `app/**`, `openapi/**`, `docs/api.md`,
  `.github/doc-sync.yml`, `package.json`, `pom.xml`, or `requirements.txt`.
  Changes to either API sync workflow also trigger validation.
- **FR-5 — Application startup:** Start the configured application on
  `windows-latest`. Wait up to 5 minutes for readiness.
- **FR-6 — Readiness:** Poll `health_check_url` when configured. Otherwise,
  poll the configured absolute OpenAPI URL.
- **FR-7 — OpenAPI retrieval:** Fetch the live OpenAPI document from an
  absolute URL. Relative OpenAPI URLs are not supported.
- **FR-8 — Formats:** Accept JSON and YAML OpenAPI documents using the header
  `Accept: application/json, application/yaml`.
- **FR-9 — OpenAPI versions:** Support OpenAPI 3.0 and 3.1. OpenAPI 2.0 is out
  of scope.
- **FR-10 — Authentication:** Support no authentication, Bearer tokens, Basic
  authentication, API-key headers, and OAuth2 client credentials.
- **FR-11 — Secret mapping:** Authentication secret names are declared in a
  standard mapping in `.github/doc-sync.yml`. Credential values come from
  GitHub Actions secrets or OIDC-generated credentials.
- **FR-12 — Retrieval retry:** Allow 180 seconds per HTTP attempt and make
  four total requests (the initial request plus three retries). Wait one second
  between requests.
- **FR-13 — Endpoint data:** Generate Markdown for:
  - endpoint path and HTTP method;
  - request parameters and headers;
  - request body and schemas;
  - response status codes and schemas.
- **FR-14 — Missing facts:** Write `Not Found` for missing or unresolved facts.
  Never infer a fact that is not supported by the OpenAPI document.
- **FR-15 — Schema references:** Resolve local `$ref` values only, up to a
  depth of 6. Mark external `$ref` values `Not Found`. Circular or excessively
  deep references must not recurse indefinitely.
- **FR-16 — Validation:** Accept valid operations and mark invalid sections
  `Not Found`. JSON/YAML syntax or document structures that prevent safe
  processing are an explicit workflow failure.
- **FR-17 — Markdown output:** Generate `docs/api.md` in the declared
  OpenAPI order, preserving tags, paths, methods, parameters, schemas, and
  response structures in the source's sequence.
- **FR-18 — Secret safety:** Never print or include credentials, tokens,
  authorization headers, raw API response bodies, or startup-command secret
  values in logs, comments, Markdown, or artifacts.
- **FR-19 — Drift baseline:** Compare the newly generated Markdown facts only
  against the committed `docs/api.md`.
- **FR-20 — Drift comparison:** Compare API operation and schema facts while
  ignoring whitespace and formatting-only prose differences.
- **FR-21 — Drift result:** Any detected drift fails the pull-request check.
- **FR-22 — PR comment:** Add or update one existing bot comment on the pull
  request. The comment contains only summary counts and status, including
  counts for paths and schemas and missing-fact findings.
- **FR-23 — Report links:** The PR comment includes links to the GitHub
  Actions workflow run and suggested-patch artifact.
- **FR-24 — Suggested patch:** Create a unified-diff artifact for manual
  application to `docs/api.md`.
- **FR-25 — Artifact retention:** Retain the suggested-patch artifact for 5
  days.
- **FR-26 — Permissions:** The workflow may require read access to contents
  and write access for pull requests, checks, actions, and issues.

## 3. Non-functional requirements

### 3.1 Resource limits

- Maximum raw OpenAPI document size: 10 MB.
- Maximum API paths: 500.
- Maximum schemas: 500.
- Maximum local `$ref` depth: 6.
- Maximum generated Markdown size: 5 MB.
- Maximum generated Markdown length: 50,000 lines.
- Application startup timeout: 5 minutes.
- OpenAPI HTTP timeout: 180 seconds per attempt.
- Retry count: initial attempt plus three retries.
- Retry interval: fixed 1-second delay.
- No hard overall GitHub Actions timeout is required.

### 3.2 Security

- Credentials must not be committed.
- Credential values must come from GitHub Actions secrets or OIDC.
- Authentication errors must be reported without leaking headers or values.
- External `$ref` resolution is prohibited; no external network fetch is made
  for schema references.
- The generated artifact must escape Markdown and HTML-sensitive content.
- Raw OpenAPI response bodies must not appear in workflow logs or comments.
- Secret redaction must be covered by security tests.

### 3.3 Reliability and error handling

- Startup failure, invalid readiness, authentication failure, HTTP timeout,
  malformed JSON/YAML, unsafe resource limits, and write failure must produce
  a clear nonzero workflow result.
- Missing OpenAPI facts are represented by `Not Found`, not omitted silently.
- Circular, external, or excessive-depth `$ref` values must not cause hangs or
  recursive expansion.
- A workflow run must fail closed for a document that cannot be safely parsed.
- Valid operations in a partially invalid document may be rendered and marked
  with `Not Found` for invalid sections.

### 3.4 Determinism

- Preserve declared source order for tags and operations.
- Generate byte-stable Markdown for an identical OpenAPI document and
  configuration.
- Drift comparison may ignore whitespace and formatting-only differences.

### 3.5 CI and testing

- The default GitHub Actions runner is `windows-latest`.
- Startup commands may use a shell configured per command.
- GitHub Actions workflow smoke tests are mandatory.
- Unit tests for OpenAPI extraction and Markdown generation are mandatory.
- Security tests for secret redaction and local/external `$ref` handling are
  mandatory.
- Integration tests with a live mock API and semantic-drift tests are
  optional unless approved separately.

## 4. Configuration contract

The initial `.github/doc-sync.yml` contract requires:

```yaml
startup_command: "application-specific command"
openapi_url: "absolute-http-or-https-url"
output_path: "docs/api.md"
```

Optional supported settings include:

- `health_check_url`;
- environment variable overrides;
- authentication secret mapping;
- shell selection for startup commands.

No configuration key may contain a credential value.

## 5. Pull-request workflow behavior

1. Activate for a matching pull-request changed-file glob.
2. Read `.github/doc-sync.yml` and environment overrides.
3. Start the application using the configured command and shell.
4. Poll the configured health URL or absolute OpenAPI URL for up to 5 minutes.
5. Fetch and validate the OpenAPI document.
6. Resolve safe local references and extract approved API fields.
7. Generate candidate `docs/api.md` Markdown.
8. Compare supported API facts with the committed `docs/api.md`.
9. On drift:
   - fail the pull-request check;
   - let the protected workflow-run reporter update or add one summary-only
     bot comment;
   - upload a unified-diff suggested patch;
   - include workflow and artifact links.
10. On no drift:
   - pass the pull-request check;
   - update or remove the existing drift comment according to workflow
     convention.

The workflow never commits candidate Markdown to the pull-request branch.

## 6. Acceptance criteria

1. A matching pull request starts the configured application and fetches the
   absolute OpenAPI URL.
2. OpenAPI 3.0 and 3.1 JSON/YAML documents produce `docs/api.md`.
3. Endpoint methods, paths, parameters, headers, request bodies, and response
   statuses/schemas appear in Markdown.
4. Missing facts appear as `Not Found`.
5. External `$ref` values are not fetched and appear as `Not Found`.
6. A local `$ref` resolves through no more than six levels.
7. Oversized specs, excessive paths/schemas, oversized Markdown, and malformed
   documents return clear failures.
8. No secret or raw API response body appears in logs, comments, Markdown, or
   the suggested patch.
9. Semantically unchanged but whitespace/formatted Markdown is not reported as
   drift.
10. Changed operation or schema facts produce drift, a failing check, one
    summary-only PR comment, and a unified-diff artifact retained for 5 days.
11. The workflow smoke test and all mandatory unit/security tests pass.

## 7. Assumptions

- The existing repository is a Python-based capstone project that may be
  extended to support this use case.
- The application is startable through `startup_command` and is reachable from
  a GitHub-hosted Windows runner.
- The absolute OpenAPI URL is public or internally reachable with approved
  authentication.
- The target branch stores `docs/api.md` as the drift baseline.
- GitHub Actions secrets or OIDC are available when authentication is required.
- Pull-request permissions allow comments and check reporting.
- Repository branch protection requires the API Documentation Sync check;
  the comment reporter is informational and does not replace the required
  check. Changes to the PR build workflow require maintainer review.
- External `$ref` resolution is intentionally unsupported.

## 8. Constraints and dependencies

- GitHub Actions.
- GitHub-hosted `windows-latest` runner.
- `.github/doc-sync.yml`.
- A configurable application startup command.
- Absolute OpenAPI endpoint.
- OpenAPI 3.0 or 3.1.
- JSON or YAML parser.
- GitHub Actions secrets or OIDC.
- GitHub pull-request comment, action, and checks permissions.
- Markdown generation and unified-diff support.

## 9. Edge cases

- Empty or unavailable OpenAPI document.
- Application startup or health-check timeout.
- Invalid Bearer, Basic, API-key, or OAuth2 credentials.
- HTTP 4xx/5xx responses and exhausted retries.
- Malformed JSON or YAML.
- OpenAPI 3.0/3.1 validation errors.
- Missing paths, operations, parameters, request bodies, responses, or schemas.
- Local and external `$ref` values.
- Circular references.
- `$ref` depth above 6.
- 501st path or 501st schema.
- Spec above 10 MB.
- Markdown above 5 MB or 50,000 lines.
- Duplicate operation IDs or tags.
- Secret-like text in operation descriptions or schema metadata.
- Unavailable workflow permissions.
- Artifact upload failure.
- PR comment API failure.
- Candidate Markdown write failure.

## 10. Explicit out of scope

- Private-repository authentication not delivered through GitHub Actions secrets
  or OIDC.
- Confluence publishing.
- Automatic documentation commit or automatic PR merge.
- OpenAPI extraction directly from framework source or annotations.
- OpenAPI 2.0.
- Scheduled synchronization pushes.
- Confluence API integration.
- External `$ref` fetching.
- Inline PR diff rendering.
- Automatic infrastructure deployment for preview environments.
- A hard overall CI job timeout.

## 11. Patient API contract

This section is the traceable Patient API contract from EPAM Confluence page
`3024974607`, “Automated API Documentation Synchronization”. It is additive to
the existing API Documentation Sync requirements.

### 11.1 Confirmed API contract requirements

- **PAC-FR-01 — API specification version:** The documented API is OpenAPI
  `3.1.0`.
- **PAC-FR-02 — Health operation:** `GET /health` is a confirmed operation.
  It has a `200` response with description `OK`. The source does not document
  parameters, request body, response headers, or a response schema.
- **PAC-FR-03 — Patient list operation:** `GET /patients` is a confirmed
  operation with summary `List patients`. It has a `200` response with
  description `Patient list`, media type `application/json`, and an array
  response whose items reference the `Patient` schema.
- **PAC-FR-04 — Patient schema:** The `Patient` schema is an object containing:
  - `patient_id` — integer;
  - `first_name` — string;
  - `email` — string;
  - `phone` — string.
- **PAC-FR-05 — Authentication:** The Patient API contract specifies no
  authentication. This does not remove the API Documentation Sync application's
  capability to support other authentication modes when separately configured.
- **PAC-FR-06 — Validation:** No additional patient data validation rules are
  confirmed beyond the documented field names and types.
- **PAC-FR-07 — Collection behavior:** `/patients` has no confirmed pagination,
  filtering, or sorting behavior.
- **PAC-FR-08 — Missing facts:** Unresolved Patient API facts must remain
  `Not Found`; they must not be inferred.

### 11.2 Patient API acceptance criteria

- **PAC-AC-01:** The generated API reference identifies OpenAPI `3.1.0`.
- **PAC-AC-02:** The generated API reference includes `GET /health` and
  `GET /patients`.
- **PAC-AC-03:** `GET /health` shows status `200`, description `OK`, and
  `Not Found` for facts the source does not document.
- **PAC-AC-04:** `GET /patients` shows status `200`, description `Patient
  list`, media type `application/json`, and an array response.
- **PAC-AC-05:** The `Patient` schema includes `patient_id`, `first_name`,
  `email`, and `phone` with their confirmed types.
- **PAC-AC-06:** The API contract does not add authentication, pagination,
  filtering, sorting, or patient validation rules that are not confirmed.

### 11.3 Patient API assumptions

- The source's `GET /health` and `GET /patients` operations describe API
  reference facts, not implementation-specific runtime behavior.
- The displayed success responses and Patient fields are the current confirmed
  contract.
- Standard 4xx/5xx handling may be required by the solution, but no exact
  Patient API response contract is confirmed.

### 11.4 Unresolved Patient API questions

- Exact 4xx/5xx status codes for `GET /health` and `GET /patients`.
- Exact error response schemas and response bodies.
- Authentication behavior remains out of scope for the Patient API contract
  unless the source is clarified; no authentication is the confirmed setting.
- Patient API business rules and workflows.
- Rules or constraints for patient fields beyond the confirmed names and types.

## 12. Reconciled approval status

- Existing API Documentation Sync requirements are preserved as the solution
  workflow and are the governing requirements for pull-request documentation
  synchronization.
- The Patient API contract in section 11 is additive and traceable to EPAM
  Confluence page `3024974607`.
- The exact 4xx/5xx response details and patient business rules/workflows remain
  unresolved and must not be invented.

---

# Addendum (2026-12-23) — APPROVED

Sections 1–12 above are unchanged approved content. Sections 13–16 below were
drafted on 2026-12-23 from `CLAUDE.md`, the existing implementation, and the
user's clarification answers. Sections 13–15 were approved by the user in chat
on 2026-12-23.

**Source of this addendum:** `CLAUDE.md` (project instructions),
`README.md`, `src/api_doc_sync/`, `src/doc_sync_capstone/profile.py`, and user
answers on 2026-12-23. The user story / `.github/copilot-instructions.md`
named in the `/requirements` command: `Not Found` (the file does not exist;
`CLAUDE.md` is its Claude Code equivalent per `docs/SDLC-GUIDE.md`). The
Confluence page was not re-fetched in this pass.

## 13. API Documentation Sync — additional requirements

Derived from `CLAUDE.md` “API Documentation Sync Rules”. They refine, and do not
replace, FR-19 to FR-24.

- **FR-27 — Semantic comparison:** Preserve semantic comparison against the
  committed `docs/api.md` baseline.
- **FR-28 — Change categories:** Report added, removed, and modified items for
  paths, operations, schemas, and schema fields.
- **FR-29 — JSON report:** Generate a JSON report of the comparison result
  (CLI option `--report`). The report must contain no credentials, tokens,
  authorization headers, or raw response bodies.
- **FR-30 — Candidate and patch outputs:** Generate candidate documentation
  and a unified-diff patch (CLI option `--patch`).
- **FR-31 — Missing baseline:** A missing, unreadable, or invalid committed
  baseline is an explicit failure with a clear message, not a silent pass.
- **FR-32 — No auto-commit:** Never automatically commit or push generated
  documentation.
- **FR-33 — Configured limits:** Respect configured input, output, timeout, and
  processing limits (see section 3.1).
- **FR-34 — Untrusted input:** Treat the configured application, the OpenAPI
  response, and pull-request code and configuration as untrusted. Do not claim
  the PR-visible workflow is a fully trusted security boundary.
- **FR-35 — Least privilege:** Preserve least-privilege workflow permissions
  and the separation between the build job and the reporting job.
- **FR-36 — Secret sourcing:** Obtain credential values only from trusted
  environment variables or approved secret/OIDC mechanisms; never pass secrets
  through command-line arguments or startup commands.

### 13.1 Acceptance criteria

- **AC-S1 (FR-28, FR-29):** For a candidate that adds, removes, or modifies a
  path, operation, schema, or schema field, the JSON report lists each under
  the matching added/removed/modified category.
- **AC-S2 (FR-29):** The JSON report and patch contain no secret value or raw
  response body (security test).
- **AC-S3 (FR-31):** Running with no `docs/api.md` baseline exits nonzero with
  the message that the baseline is missing.
- **AC-S4 (FR-32):** After any run, the working tree is not committed to or
  pushed.
- **AC-S5 (FR-36):** No secret appears in process arguments or the configured
  startup command.

### 13.2 Amendments from design review (approved 2026-12-23)

- **FR-37 — Missing facts block:** A missing (`Not Found`) fact in the
  generated documentation fails the pull-request check.
- **FR-38 — Report detail:** The JSON report contains baseline and candidate
  added/removed/modified detail for paths, operations, schemas, and schema
  fields. The PR comment contains only bounded counts per category, with no
  names or specification content.
- **FR-39 — Patch status:** The report states the patch status (`published`,
  `withheld_unsafe`, or `not_applicable`). A withheld patch is explained in the
  comment and is not linked.
- **FR-24 clarification (user decision, 2026-12-23, review finding CR-1):** The
  suggested patch is the unified diff from the pull request's `docs/api.md` to
  the documentation generated from the live API, so it can be applied to the PR
  branch. If the PR has no `docs/api.md`, the patch is the full generated
  document. If the PR's `docs/api.md` already matches the live API, no patch is
  produced (`patch_status` is `not_applicable`).
- **AC-S3 refinement:** A missing baseline prints an explicit message in
  addition to the nonzero exit.
- **AC-S6 (FR-37):** A document with a missing fact and no drift exits nonzero.
- **AC-S7 (FR-38):** A baseline-only drift produces baseline detail in the JSON
  report and category counts in the comment.
- **AC-S8 (FR-39):** An unsafe patch yields `withheld_unsafe`, no patch link,
  and a stated reason.

## 14. Technical Profile Generator — baseline requirements

**Scope decision (user, 2026-12-23):** baseline only. These requirements
describe the behavior of `src/doc_sync_capstone/profile.py` as it exists today.
They introduce no behavior change and preserve the approved constraint that the
generator stays independent of API Documentation Sync.

### 14.1 Functional requirements

- **TP-FR-01 — Purpose:** Generate a local Markdown draft Technical Profile for
  a public GitHub repository, using repository evidence only.
- **TP-FR-02 — Input:** Accept one URL of the form
  `https://github.com/<owner>/<repository>` (optional `.git` suffix). Reject
  other schemes and hosts, embedded credentials, query strings, fragments,
  extra path segments, and invalid owner/repository names with a clear error.
- **TP-FR-03 — Evidence sources:** Use only GitHub repository metadata
  (full name, description, default branch), language list, the default-branch
  file tree, `README.md`, and tracked `package.json`, `requirements.txt`, and
  `pom.xml` files.
- **TP-FR-04 — No inference:** Do not infer technology, runtime, or dependency
  facts that are not directly present in those sources.
- **TP-FR-05 — Missing facts:** Render every missing fact as `Not Found`.
- **TP-FR-06 — README summary:** Summarize the first prose paragraph of the
  first `README.md` found (paths sorted), truncated to 500 characters.
- **TP-FR-07 — Manifest summaries:** Summarize each manifest found:
  - `package.json`: name, version, Node engine, dependencies/dev/peer
    dependencies;
  - `requirements.txt`: pinned/declared requirement names and specifiers;
  - `pom.xml`: artifactId, version, Java runtime property, dependencies.
- **TP-FR-08 — Output format:** Write Markdown with exactly these sections:
  title, `Repository` (URL, Description, Default branch, Languages),
  `README summary`, and `Dependency and runtime manifests`.
- **TP-FR-09 — Output path:** Write to the path given by `--output` (the code
  default is `technical-profile.md` in the current directory). Refuse to
  overwrite an existing file unless `--force` is given (exit code 2).
- **TP-FR-10 — No code execution:** Never execute repository code.
- **TP-FR-11 — No publishing:** Do not publish to Confluence.

### 14.2 Error handling (user decision: fail explicitly)

- **TP-FR-12:** GitHub API failure (HTTP error, timeout, connectivity),
  rate limiting, invalid JSON, an incomplete/truncated file tree, a supported
  file over 1 MB, a non-UTF-8 or non-base64 file, a malformed manifest, or a
  `pom.xml` with DTD/entity declarations is an explicit failure: nonzero exit,
  a clear message, and no partial profile written. An error is not treated as
  evidence that a fact is absent.
- **TP-FR-13:** An output write failure is an explicit nonzero failure.

### 14.3 Non-functional requirements

- **TP-NFR-01 — Security:** Redact credentials, tokens, private keys, bearer
  values, and URL-embedded credentials from every free-text value before
  output. Escape Markdown and HTML-sensitive characters.
- **TP-NFR-02 — Limits:** 1 MB maximum per inspected file; 15-second timeout
  per GitHub API request.
- **TP-NFR-03 — Safe parsing:** XML is parsed only after rejecting DTD/entity
  declarations.
- **TP-NFR-04 — Independence:** No changes to `src/doc_sync_capstone/` are
  authorized by this addendum.
- **TP-NFR-05 — Testing:** Every function has unit tests; the suite runs with
  `python -m unittest discover -s tests -v`.

### 14.4 Acceptance criteria

- **TP-AC-01:** A valid public repository URL produces a Markdown file with the
  sections in TP-FR-08.
- **TP-AC-02:** A repository with no `README.md` or manifests shows
  `Not Found` for the README summary and manifests.
- **TP-AC-03:** An invalid URL (non-GitHub host, extra path, credentials,
  query) exits nonzero without a network request.
- **TP-AC-04:** An existing output file is not overwritten without `--force`.
- **TP-AC-05:** A seeded secret in a README, description, or manifest does not
  appear in the output.
- **TP-AC-06:** A malformed manifest, an over-1 MB file, a truncated tree, or a
  GitHub API error exits nonzero and writes no output file.
- **TP-AC-07:** No code from the target repository is executed and nothing is
  published to Confluence.

## 15. Additional out-of-scope items

- Any behavior change to the Technical Profile Generator (baseline only).
- Additional Technical Profile sections or manifest types (for example
  `build.gradle`, `pyproject.toml`).
- Private-repository access for the Technical Profile Generator.
- Confluence publishing of the Technical Profile.
- Patient API 4xx/5xx codes, error schemas, and business rules (see 15.1).

### 15.1 Open Questions

- **OQ-1:** Patient API 4xx/5xx status codes, error schemas, and patient
  business rules/workflows: `Not Found` in the source; `Open Question` (carried
  from section 11.4; not invented).
- **OQ-2:** The Confluence source page was not re-fetched on 2026-12-23
  (connectors need authentication); sections 1–12 reflect version 1 observed on
  2026-12-07. `Open Question`: is a re-fetch required before approval?
- **OQ-3:** The Technical Profile code default output is
  `technical-profile.md`, while the repository's sample is
  `docs/technical-profile.md`. Baseline records the code default; `Open
  Question`: is the default location to be changed later?
- **OQ-4:** `README.md` says the PR workflow “conditionally” updates the PR
  comment; FR-22 requires add-or-update of one comment. `Open Question`: what
  is the exact condition?

## 16. Approval status (addendum)

- Sections 1–12: approved and reconciled 2026-12-07 (unchanged).
- Sections 13–15 and the §13.2 amendments (FR-37 to FR-39): **approved by the
  user in chat on 2026-12-23.** Open
  Questions OQ-1 to OQ-4 remain unresolved and are carried forward as
  `Open Question`.
- No code, architecture, or plan documents were modified in this step.
