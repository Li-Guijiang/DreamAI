# 0042 — Workflow checks adopted from mature open-source projects

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

A review of established Python projects (Ruff, Pydantic) showed several
practices this repository lacked, and one defect the lack had already caused.

The most concrete problem was duplicate CI steps. Five delivery guards were
invoked twice after repeated edits to the workflow. The job stayed green and
the extra runtime went unnoticed. The existing CI coverage check asked only
"is this tool mentioned?", never "how many times?".

Other gaps were structural:

1. Dependencies had no automatic update path.
2. No security disclosure policy existed at the repository root, so a reporter
   had no private channel or response expectation.
3. No pre-commit configuration existed; local checks and CI were maintained
   by hand.
4. pytest accepted misspelled markers and colliding parametrization IDs. Three
   test files had duplicate IDs that pytest silently disambiguated.
5. Ruff enabled only E/F/I/UP/B, leaving correctness and simplification rules
   unused.
6. A change that makes a hot path ten times slower still passes every test.

## Decision

1. `check_ci_tool_coverage` now counts invocations and fails on repeats.
   Every guard must appear exactly once.
2. Add `.github/dependabot.yml`: weekly pip and GitHub Actions updates, with
   the test toolchain and web framework grouped so they are reviewed together.
3. Add root `SECURITY.md`: supported versions, private reporting, scope,
   response windows and the hardening already enforced in code.
4. Add `.pre-commit-config.yaml` using the official pre-commit-hooks and
   ruff-pre-commit repositories, plus a local hook for the guard inventory.
5. Enable pytest `strict = true`; give colliding parametrizations explicit IDs.
6. Extend Ruff with C4, PTH, T10, PIE, RET, YTT, RUF and SIM. RUF001/002/003
   are excluded because the prose is Chinese; RUF100 is excluded because a
   single-rule run cannot validate `noqa` comments that suppress other rules.
7. Add `web/tools/bench.py`: five pure-Python hot paths, measured with
   `time.perf_counter`, with ceilings one to two orders of magnitude above a
   warm run. It needs no third-party package and runs in CI.

## Consequences

- A repeated workflow edit fails locally instead of doubling CI time.
- Dependency and security reports have a defined path.
- Strict markers and a wider lint set catch errors before they reach CI.
- A gross performance regression fails a named check rather than surfacing as
  unexplained latency.

## Verification

```bash
python web/tools/check_docs_index.py
python web/tools/bench.py
pytest
pre-commit run --all-files
```
