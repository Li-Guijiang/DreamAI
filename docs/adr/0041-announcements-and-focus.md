# 0041 — Announcements, focus and the parts of accessibility a guard can hold

- **Status:** Accepted
- **Date:** 2026-12-13

## Context

The site already had a skip link, `aria-live` regions, labelled controls and
`prefers-reduced-motion` handling. Three gaps remained, each invisible to anyone
testing with a mouse and a screenshot:

1. **Per-token announcements.** `#chat` is `aria-live="polite"` and the answer
   grows one token at a time. A screen reader re-announces the growing paragraph
   on every mutation, which is unusable for a long reply.
2. **A slider with no focus ring.** `input[type="range"]` set `outline: none` and
   nothing replaced it, so a keyboard user adjusting message size or motion speed
   could not see which control had focus. The search box and composer had their
   own focus styling; the slider did not.
3. **No contract for either.** Nothing stopped the next edit from removing the
   `aria-busy` call or reintroducing a bare `outline: none`.

## Decision

- `setStreaming` toggles `aria-busy` on `#chat`. While busy, assistive technology
  waits for the final text and announces it once.
- Range inputs get `:focus-visible` with the accent outline and an offset, so the
  ring sits outside the track.
- Pin both behaviours with a source contract test: `#chat` must stay a polite
  live region, `setStreaming` must set `aria-busy`, and transient toasts must stay
  assertive.

## Consequences

- A screen-reader user hears one complete answer instead of a stream of partial
  ones.
- Keyboard focus is visible on every control in the settings panel.
- Renaming `setStreaming` or dropping the busy flag fails a test that names the
  reason, rather than silently regressing accessibility.

## Verification

```bash
pytest tests/test_stream_announcement.py
node --check web/web/assets/js/app.js
python web/tools/check_site.py
python web/tools/check_contrast.py
```
