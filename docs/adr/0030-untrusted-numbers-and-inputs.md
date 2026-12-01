# 0030 — Untrusted numbers and inputs

- **Status:** Accepted
- **Date:** 2026-12-01

## Context

Every number that crosses a boundary was being trusted too early. The failures
were different in shape but shared one cause: a parser accepted a value that
was syntactically valid and semantically meaningless.

1. `json.loads` accepts `NaN` and `Infinity` by default. `int(float("nan"))`
   raises `ValueError`; `int(float("inf"))` raises `OverflowError`. A single
   malformed upstream usage chunk (`{"usage":{"prompt_tokens":NaN}}`) therefore
   aborted an entire SSE stream. The same values reached `estimate_cost()`,
   the CLI's session ledger, `float()`-based environment parsing and the
   animation-speed multiplier, where every comparison against `NaN` is False
   and `max(0.25, min(4.0, nan))` silently produced the upper bound.
2. Regular expressions for contact masking used two overlapping character
   classes with unbounded `+`. A 50 KB non-email string took 2.4 seconds,
   because the engine retried from every position. Both the local identity
   layer and the web visitor-message path call this on every turn.
3. `response.aiter_lines()` buffers a line until a newline arrives. An
   upstream that never sends one can stream an unbounded line, which is then
   handed to `json.loads` and amplified into a second object graph.
4. A restored usage snapshot validated that every counter was finite and
   non-negative but never bounded the **number of keys**. A truncated or
   hand-edited file with millions of keys was accepted at startup.
5. A trusted proxy's `X-Real-IP` was used verbatim as a rate-limiter key.
   Values such as `unknown` or `1.2.3.4:5678` are not addresses and create
   buckets that no real client can share. `X-Forwarded-Proto` was likewise
   accepted without restricting it to the two schemes the cookie code knows.

## Decision 1 — Reject non-finite values at the parsing boundary

`math.isfinite()` is applied in `_count()` (web adapters), `_token_count()`
(local usage ledger), `_count()` (both pricing modules), `_env_float()` /
`_env_optional_float()` (web config) and `_animation_speed()` (CLI config).
A bad value becomes zero, `None`, or the documented default rather than an
exception or a silent extreme. Both pricing implementations and both usage
ledgers keep parity tests so the two copies cannot drift.

## Decision 2 — Bound shapes, not just values

- Contact masking skips text without `@` and uses RFC-bounded quantifiers
  (`{1,64}`, `{1,255}`, `{2,63}`). The 50 KB case dropped from 2.4 s to
  under 1 ms.
- `MAX_SSE_LINE_CHARS` (256 KiB) rejects an oversized line before parsing.
- Restored snapshots cap map entries at 4096 and model rows at 1024;
  rejection is all-or-nothing, leaving the previous counters intact.

## Decision 3 — Validate forwarded headers as data

`forwarded_ip()` parses the candidate with `ipaddress` and falls back to
`X-Forwarded-For` when `X-Real-IP` is not an address.
`forwarded_proto()` accepts only `http` or `https`, case-insensitively.

## Decision 4 — Owners' dossiers and copy

Both `OwnerProfile.from_dict()` implementations caught `TypeError` and
`ValueError` when parsing `age`, but `int(float("inf"))` raises
`OverflowError`. A hand-edited dossier could abort profile loading on either
surface. Both now check `math.isfinite()` first, with a parity test.

The CLI's user-facing lines and the pricing vision document used warning and
check-mark pictographs as emphasis. They now use plain text labels, and
`web/tools/check_copy.py` guards documents and CLI messages against those
symbols and against conversational filler wording. Functional terminal spinner
glyphs and arrow characters are deliberately outside the guard's scope. The
guard also scans frontend JavaScript and HTML for banned wording, but not for
status glyphs: those are interface elements rather than emphasis in prose.

## Consequences

- A malformed upstream, a mistyped environment variable, a corrupted snapshot
  or an unusual proxy header can no longer crash the service, hang a request
  or distort the usage dashboard.
- Contact masking stays linear on long answers.
- Tests cover each boundary, including cross-surface parity for pricing and
  usage, and time budgets for the two masking implementations.
