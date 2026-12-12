# 0039 — Two budgets with the same name, and a digest that must never abort

- **Status:** Accepted
- **Date:** 2026-12-12

## Context

`build_digest(messages, max_chars=600)` and
`compress_history(messages, max_chars, keep_turns=6)` both take a parameter
named `max_chars`, but they mean different things: the first is the size of the
digest it produces, the second is how much retained history may be skipped.

The `keep_turns=0` branch of `compress_history` passed its own budget into
`build_digest` as the digest budget. With a settings value of 10000 this produced
a "summary" thousands of characters long — the opposite of a digest.

Two malformed-input failures were found alongside it:

1. `compress_history(..., max_chars=None)` raised `TypeError` at
   `total <= max_chars`, before any folding could happen.
2. `build_digest([0])` called `.get()` on an integer. A hand-edited session
   snapshot can hold non-dict entries; one bad entry aborted the whole reply.

The same pattern appeared in `installerUrl("../../evil.exe")`: the traversal
stayed on the trusted host, so the host check passed, but the URL escaped the
`/downloads/` directory. `validateManifest` already rejected that spelling;
the URL builder had no independent check.

## Decision

- Normalise a broken numeric budget to zero at the point of use:
  `value if isinstance(value, (int, float)) and math.isfinite(value) else 0`.
- Keep the two budgets separate. `keep_turns=0` calls `build_digest` without
  forwarding the history budget.
- Skip non-dict entries while building a digest instead of raising.
- Require installer URLs to resolve under `/downloads/`, independently of any
  upstream validation.

## Consequences

- A damaged snapshot degrades to a shorter history, not a failed reply.
- A zero-turn request produces a bounded summary rather than a huge one.
- A caller that bypasses manifest validation still cannot redirect a download.

## Verification

```bash
pytest tests/test_history_compression.py tests/test_digest_budget.py
node desktop/test/installer-url.test.js
node desktop/test/ci.js
```
