# Changelog

## Unreleased

### Added (capstone rubric gaps)

- Claude Code guard hooks (`.claude/settings.json`, `.claude/hooks/`): block
  `git push`, force/hard resets, secrets on the command line and in written
  files, and `.env` writes; ask before commit/add/PR actions and edits to the API
  sync security controls; run the unit suite after Python edits. 69 new tests.
- Dependency vulnerability check recorded in `docs/verification.md` and
  `docs/code-review.md`: `PyYAML` clean; findings for the `setuptools>=69`
  build floor and the local `pip` (no changes made).

### Changed

- API Documentation Sync: the JSON report adds `baseline_changes` and replaces
  `patch_path` with `patch_status` (`published`, `withheld_unsafe`,
  `not_applicable`) — **breaking for consumers of `patch_path`**. A missing
  (`Not Found`) fact failing the check is now a specified requirement (FR-37).
- The suggested patch now diffs the PR's `docs/api.md` against the live API; a
  missing baseline prints an explicit message.
- The protected PR reporter shows added/removed/modified counts only, links the
  patch only when it was published, and states when it was withheld.

### Added

- Tests for drift detail categories, report redaction, patch status, workflow
  secret/commit rules, Technical Profile CLI errors, and a Node-driven reporter
  test (skipped when Node is unavailable).
- Requirements FR-27 to FR-39 and Technical Profile baseline requirements,
  architecture and design-review addenda, implementation plan, code review, and
  verification record in `/docs`.

### Earlier unreleased entries

- Add API Documentation Sync CLI, OpenAPI extraction, Markdown rendering,
  semantic drift detection, unified-diff reporting, and mock integration tests.
- Add GitHub Actions PR build/report jobs and package setup documentation.
- Add a read-only Python CLI that generates a secret-aware Markdown Technical
  Profile from a public GitHub repository.
- Add unit tests, GitHub Actions test workflow, and Copilot SDLC agents, prompts,
  and skill guidance.
- Document requirements, architecture, design decisions, and implementation
  evidence in `/docs`.
