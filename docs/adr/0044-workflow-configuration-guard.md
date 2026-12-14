# 0044 — Workflow configuration deserves the same guard treatment as code

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

ADR 0042 adopted workflow checks from mature open-source projects: pytest
strict mode, a wider Ruff rule set, pre-commit hooks, Dependabot, a security
policy and a hot-path benchmark. Those settings live in configuration files
that no test executed. Removing one would leave the entire suite green.

This is the same gap the repository had already closed for deployment
configuration (`check_deploy.py`) and theme colours (`check_contrast.py`):
a rule that is written down but not executed is not a rule.

## Decision

Add `check_workflow.py`, which parses `pyproject.toml` and verifies:

1. pytest `strict` is enabled;
2. every adopted Ruff rule family is still selected;
3. `.github/dependabot.yml`, `.pre-commit-config.yaml` and `SECURITY.md`
   exist;
4. pre-commit still runs Ruff;
5. CI still invokes the benchmark;
6. no delivery guard is invoked more than once.

The guard runs in CI and has negative tests that remove each setting in a
synthetic tree.

## Consequences

- Reverting a workflow decision now fails a named check with a reason.
- The list of adopted rules is explicit and reviewable in one place.
- The guard does not re-run the tools themselves; that remains the job of CI.
  It checks only that the decisions are still in force.

## Verification

```bash
python web/tools/check_workflow.py
pytest tests/test_workflow_invariants.py
```
