# 0032 — Desktop and browser boundaries

- **Status:** Accepted
- **Date:** 2026-12-03

## Context

The Python core had been hardened in previous rounds, but the desktop and
browser layers still trusted several values: filenames from a model, byte
budgets interpreted as character counts, unbounded directory listings, and
restored `localStorage` entries whose shape was never checked.

1. `sanitizeFilename()` in both `local-tools.js` and `documents.js`, and
   `sanitizeName()` in `agent.js`, stripped illegal characters but not Windows
   reserved device names. `CON.md` and `NUL.md` were accepted as output paths.
2. `readFile()` sliced the decoded string by `maxBytes`. A CJK character is
   three bytes, so a 20-byte budget returned 60 bytes.
3. `writeFiles()` had no limit on file count or size; one model reply could
   fill the disk. It also wrote entries one by one, so an oversized file left
   a partially written batch.
4. `listDir()` capped recursion depth but not entry count. A large project
   returned thousands of entries into the model's context.
5. `logCommand()` wrote the raw command, so a newline in model output forged
   an extra audit entry.
6. The artifact preview iframe allowed `allow-forms`, `allow-modals` and
   `allow-scripts`. Together with `allow-same-origin` (if ever added) that
   would expose the visitor's BYOK key in `localStorage`.
7. `loadStorage()` restored sessions, settings, memory, prompts and knowledge
   with only presence checks. A malformed message or a non-finite temperature
   produced rendering failures or requests the server rejected.

## Decision 1 — Sanitize names against the target filesystem

A shared reserved-name pattern (`CON|PRN|AUX|NUL|COM1-9|LPT1-9`, with any
extension) prefixes a selected name with `_`. Trailing dots and spaces are
removed because Windows strips them on write. Filenames, document names and
project names all follow the same rule. Collision loops stop after 10,000
candidates with an explicit error instead of running forever.

## Decision 2 — Treat bytes as bytes

`readFile()` slices the `Buffer` before decoding and drops a single trailing
replacement character from a partial UTF-8 sequence. `writeFiles()` validates
every entry (max 200 files, 2 MiB each) before writing any of them.

## Decision 3 — Bound what the model can see and what the log can hold

`listDir()` stops at 2,000 entries and reports `truncated`. Command log lines
have control characters folded to spaces, keeping one command on one line.

## Decision 4 — Isolate the preview and validate restored state

The preview iframe is narrowed to `sandbox="allow-scripts"`; `check_site.py`
fails the build if `allow-same-origin`, forms, modals or popups reappear.

`loadStorage()` checks element types, caps sessions at 200, memory at 200,
prompts at 100 and knowledge documents at 100, clamps temperature to 0–2 with
a NaN-safe fallback, and rejects non-string or overlong model ids. The cached
install probe now requires a semver-shaped version and finite timestamp.

## Decision 5 — Run the new checks in CI

`desktop/test/ci.js` runs every dependency-free desktop suite in its own child
process. Separate processes matter because several suites are asynchronous and
terminate with `process.exit(1)`; requiring them in-process let the runner
finish before their assertions completed. CI now calls this one entry instead
of naming six files by hand, so a new suite is added in one place. The copy
guard also covers `desktop/README.md`.

The service worker excluded `/api/` from its cache but not `/downloads/`, so
downloading a 120 MB installer also wrote it into Cache Storage. The fetch
handler now skips that path, and `check_site.py` fails if the exclusion is
removed.

The docs page's copy button stores its label in a `WeakMap` on first click and
clears the previous timer before setting a new one. Reading `textContent` on
every click treated the transient "copied" text as the original and left the
button stuck after a rapid second click.

## Consequences

- Desktop writes cannot target Windows devices or run unbounded collision
  loops, and one reply cannot exhaust disk or context.
- Byte budgets are honoured for multibyte text; the audit log cannot be forged.
- Model-rendered previews stay in an opaque origin.
- Corrupt or stale browser storage degrades to defaults instead of breaking
  the chat UI.
