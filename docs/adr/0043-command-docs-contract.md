# 0043 — The README command table is a contract, not prose

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

The CLI's own `/help` text listed 15 commands. The README command table listed
11. Four commands — `/stats`, `/profile`, `/quit` and `/exit` — were invisible
to a reader who started from the documentation. Nothing failed: the CLI worked,
the README rendered, and no test compared the two lists.

This is the same failure shape as the duplicate CI steps found earlier: two
sources of truth, both individually valid, silently out of sync.

## Decision

1. Add the four missing commands to the README table.
2. Extend `check_docs_index.py` with `check_command_docs`, which extracts
   commands from `HELP_TEXT` in `dream_ai/cli.py` and compares them with the
   backticked commands in the README. A command printed by `/help` but absent
   from the README fails the check.
3. Add the synthetic CLI help and root README to the `make_tree` fixture used
   by the CLI tests, so the new invariant is exercised there too.

## Consequences

- Adding a command requires documenting it in the same change.
- The check is intentionally one-directional in its failure list: it reports
  commands the CLI advertises but the README omits. A README entry with no CLI
  implementation is a separate documentation error that a human should review,
  because the CLI also accepts aliases such as `/reset` that are not printed in
  `/help`.

## Verification

```bash
python web/tools/check_docs_index.py
pytest tests/test_command_docs.py tests/test_docs_index.py
```
