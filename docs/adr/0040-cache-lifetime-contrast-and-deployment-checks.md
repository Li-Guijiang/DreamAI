# 0040 — Cache lifetime, contrast floors and checks that read the deployment

- **Status:** Accepted
- **Date:** 2026-12-13

## Context

A second audit round found four defects that no existing test could see, because
each lives outside the Python process:

1. **Cached past the fix.** `app.css` was edited to raise contrast, but its
   `?v=` string stayed at `2.1.0`. With `/assets/` served `expires 7d`, returning
   visitors would keep the low-contrast stylesheet for a week. Versioned URLs
   exist to make updates immutable-safe; the version was not bumped.
2. **Seven colour tokens below AA.** In the light theme, `--text-3` was 3.56:1 and
   `--gold` 2.81:1 against the page background; the AA floor for body text is
   4.5:1. `docs.css` and `download.css` each carry their own `:root` with the same
   `--text-3: #767e90`, 4.22:1 on a card surface.
3. **No budget on the largest files.** 232 KB of CSS and 231 KB of JS ship to
   every first-time visitor, plus 151 KB of vendor libraries that no check
   counted.
4. **One image without dimensions.** `desktop-preview.png` had no `width` or
   `height`, so the download page reflowed when it loaded.

The common thread: the invariants were known, stated in comments, and unenforced.

## Decision

- Cache versioned assets for a year and send `expires -1` on every HTML page, so
  a release is visible immediately while immutable assets stay cached.
- Set the light-theme tokens to AA-compliant values and lighten the dark-theme
  `--text-3` (4.22:1 on `--surface-2`), keeping hue and darkening only enough to
  clear the floor.
- Add `check_contrast.py`, which computes WCAG contrast for every `:root` and
  `html[data-theme="light"]` block in every stylesheet. Text tokens need 4.5:1;
  decorative tokens 3:1.
- Add `check_budget.py` with explicit byte budgets for CSS, JS, vendor libraries
  and pages, plus a compressibility floor that catches binaries dressed as text.
- Add `check_deploy.py` for the nginx and systemd invariants that only exist on
  the server.
- Extend `check_site.py`: an `<img>` needs both dimensions, and no page may carry
  an inline `<script>` or `<style>` that the shipped CSP would block.
- Add `check_ipc.py`: every invoked channel needs a handler, every listener an
  emitter, and the preload must still expose the bridge.

## Consequences

- Changing a stylesheet now requires bumping its pinned version; the contrast and
  budget checks make the reason explicit.
- A theme colour that fails WCAG fails the build, in whichever stylesheet it
  lives.
- Deployment drift (a dropped header, a shortened cache, a lost service hardening
  line) fails locally instead of on the server.
- Adding a renderer IPC call without a handler fails before packaging.

## Verification

```bash
python web/tools/check_contrast.py
python web/tools/check_budget.py
python web/tools/check_deploy.py
python web/tools/check_ipc.py
python web/tools/check_site.py
pytest tests/test_contrast.py tests/test_asset_budget.py tests/test_deploy_invariants.py tests/test_ipc_channels.py
```
