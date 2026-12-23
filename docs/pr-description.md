# Pull Request Description

## Summary

Closes two capstone rubric gaps. OQ-5: the guard hooks that `CLAUDE.md` and
`docs/SDLC-GUIDE.md` describe now exist (`.claude/settings.json` plus three hook
scripts and a shared helper), with 69 tests. A dependency vulnerability check was
run and recorded: the runtime dependency `PyYAML` is clean, and two findings
elsewhere (the `setuptools>=69` build floor and the local `pip`) are documented,
not changed.

## Changes Made

- **`.claude/settings.json`:** wires `PreToolUse` hooks for Bash and for
  Write/Edit/MultiEdit/NotebookEdit, and a `PostToolUse` hook for edits.
- **`.claude/hooks/guard_bash.py`:** denies `git push`, force/hard resets
  (`reset --hard`, forced `clean`/`checkout`), secrets on the command line,
  printing token variables, environment dumps and `gh auth token`; asks before
  `git commit`, `git add`, `gh pr create` and `gh pr merge`.
- **`.claude/hooks/guard_write.py`:** denies credential-shaped content and `.env`
  writes; asks before editing CODEOWNERS, the doc-sync workflows/config and
  `security.py`; credential-shaped content under `tests/` is an *ask* because the
  suite seeds fake secrets.
- **`.claude/hooks/run_tests.py`:** runs the unit suite after a Python edit under
  `src/` or `tests/` and feeds failures back.
- **`.claude/hooks/hook_common.py`:** shared token shapes, payload parsing and
  decision output.
- **`tests/test_hooks.py`:** 69 tests covering every function, the real scripts
  as subprocesses, and `settings.json` wiring. Fake credentials are built at
  runtime so no secret-shaped literal is committed.
- **Docs:** `docs/verification.md` section N (hooks and the dependency check),
  `docs/code-review.md` (CR-8 and CR-9 closed; CR-10 to CR-12 added),
  `docs/design-review.md` (DR-14/OQ-5 resolved), `docs/impl-plan.md`,
  `docs/SDLC-GUIDE.md` (actual hook behavior), `CHANGELOG.md`.
- **Not changed:** `src/`, the workflows, `pyproject.toml`, `requirements.txt`,
  and `src/doc_sync_capstone/` (verified unchanged against `main`).

## Test Evidence

Local run, Windows, Python 3.14.0 (full record in `docs/verification.md`
section N):

- `python -m unittest tests.test_hooks` — `Ran 69 tests` … `OK`.
- `python -m unittest discover -s tests -v` — `Ran 293 tests in 11.264s` … `OK`
  (224 before this branch).
- `python -m unittest discover -s tests/integration -v` — `Ran 7 tests` … `OK`.
- `python -m compileall -q src tests .claude/hooks` — exit 0; YAML and
  `settings.json` parse.
- Subprocess smoke test of the real hook scripts: `git push origin x` → deny;
  `git commit -m "push it"` → ask; `ls -la` → allow; `echo $GH_TOKEN` → deny; a
  write to `.env` → deny.
- **Dependency check** (OSV queried by exact name and version; `pip_audit` not
  installed, nothing installed): `PyYAML==6.0.5` **0 advisories**;
  `PyYAML==6.0.2` (declared floor) **0**; `setuptools==69.0.0` (build floor)
  **7 IDs**; `pip==25.2` (local venv) **12 IDs**.
- **CI link:** not available at the time this description was written; see the PR
  checks and the follow-up comment.

## Known Limitations

- **Only one hook path was observed live.** After the hooks were written, the
  `guard_bash` deny for `git push` fired in the same Claude Code session (it
  blocked this branch's own push, so the push was run by the user). The other
  paths (`guard_write`, the `ask` prompts, `run_tests`) are verified by unit tests
  and subprocess smoke tests only.
- The hooks are a best-effort guard, not a security boundary; they can be bypassed
  by indirection they cannot see. `git push` is denied by design, so pushes are
  run by the user (`! git push ...`).
- CR-10: the `setuptools>=69` floor admits versions with known advisories
  (highest fix listed: 84.1.0). Build isolation normally installs the newest
  version. Not changed because raising the floor needs a Python 3.10 support
  check. `wheel` has no floor and was not queried.
- CR-11: the local virtualenv's `pip 25.2` has 12 advisory IDs (highest fix listed:
  26.2.0). It is a local tool, not a declared dependency, and was not upgraded.
- The vulnerability check depends on the OSV database as of 2026-12-23 and
  covers the versions queried, not whatever CI resolves on each run.
- Still open from earlier: OQ-6 (`fetch_artifact.py`), OQ-7 (artifact filename),
  CR-5 to CR-7, Patient API 4xx/5xx and business rules.

## Reviewer Checklist

- [ ] Confirm the hook rules match `docs/SDLC-GUIDE.md` and `CLAUDE.md`, including
  the decision to deny (not ask) on `git push`.
- [ ] Review `guard_bash.py` and `guard_write.py` for false positives that would
  block normal work, and for bypasses you care about.
- [ ] Check `.claude/settings.json` and try the hooks in a fresh Claude Code
  session (the `guard_bash` push deny was already seen firing once).
- [ ] Run `python -m unittest discover -s tests -v` (293 tests).
- [ ] Decide on CR-10 (raise the `setuptools` floor?) and CR-11 (upgrade local
  `pip`?).
- [ ] Confirm `src/doc_sync_capstone/` and the workflows are unchanged.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
