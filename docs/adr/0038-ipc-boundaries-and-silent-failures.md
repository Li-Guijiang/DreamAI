# 0038 — Boundaries at the IPC edge, and failures that never raise

- **Status:** Accepted
- **Date:** 2026-12-12

## Context

The desktop app's main process exposes helpers to the renderer through a
preload bridge. Those helpers were written for well-formed payloads from our
own UI. A broad probe with malformed values found three cases where a bad IPC
payload became a native `TypeError` in the main process:

1. `fetchManifest(null)` read `options.url` synchronously, before the Promise
   and its `fail()` handler existed. An uncaught exception in the main process
   is a crash, not a failed update check. A second read of `options.etag` inside
   the Promise had the same problem.
2. `installerUrl(manifest)` indexed `manifest.file` without checking that the
   manifest was an object. The update feed is network data, so a malformed
   response is a realistic input.
3. `categoryOf(filename)` passed its argument straight to `path.extname`, which
   throws on non-strings.

A separate class of defect does not raise at all. The slash-menu popover used
`background: var(--panel)`, but `--panel` was declared neither in either theme's
`:root` nor by any script. Browsers drop an unresolved `var()` declaration, so
the popover had no background in light or dark mode. The page still rendered,
which is why nobody noticed.

The existing DOM guard only checked `#id` selectors. A renamed class used by
`querySelector(".name")` fails just as quietly: the guard clause returns and
the feature never runs, while the static markup still looks right.

## Decision

- Validate IPC and network payloads at the entry point, before dereferencing.
  A malformed value produces one of our own error types with an actionable
  message.
- Add a CSS variable guard. A `var(--x)` reference must be declared in CSS or
  injected at runtime with `setProperty("--x", …)`. Runtime variables are
  discovered from the scripts, not hard-coded in the guard.
- Add a class selector guard alongside the id guard. Declared classes include
  markup `class="…"`, `el(..., { class: "…" })`, template literals used for
  conditional classes, `classList` calls and `className` assignments.
- Both new guards run in CI. The CI coverage guard checks that they are wired,
  because a guard nobody runs cannot protect anything.

## Consequences

- A malformed update manifest no longer crashes the desktop main process.
- The slash menu has a visible background in both themes.
- A renamed CSS variable or class fails at commit time rather than becoming a
  visual defect that only a screenshot reveals.

## Verification

```bash
node desktop/test/ipc-boundaries.test.js
node desktop/test/ci.js
python web/tools/check_css.py
python web/tools/check_classes.py
python web/tools/check_docs_index.py
pytest tests/test_css_variables.py tests/test_class_refs.py
```
