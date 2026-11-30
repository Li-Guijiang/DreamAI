# 0029 — Failover attribution and tool resource bounds

- **Status:** Accepted
- **Date:** 2026-11-30

## Context

A failover and several locally generated tool arguments had one thing in
common: they were accepted without checking what they would cost, and the
failure only showed up after the damage was done.

1. When the primary model failed before emitting a token,
   `stream_with_fallback()` switched to the secondary model. The rest of the
   route still treated the turn as a primary-model answer: the cache key was
   built from the primary model name, the cost used the primary price table,
   the success log and the `done` event named the primary. Once the primary
   recovered, the same question replayed a different model's answer.
2. The desktop shell stopped a dev server with `spawn("taskkill", ...)`
   and `exec("taskkill ...")` attached to neither an `error` listener nor a
   completion callback. A missing executable or a denied kill surfaced as an
   unhandled error and exited the Electron main process.
3. The calculator used `ast` allowlisting but placed no bound on the
   expression. `9**9**9` computed the inner exponent first and then tried to
   build an astronomically large integer, hanging the process. A model can
   generate such an expression in one tool call.
4. The web search tool read the entire upstream response and accepted a query
   of any length. A malformed upstream could return an unbounded body.
5. Memory files were read whole with no size check, and a failed atomic write
   left a `.tmp` file behind.

## Decision 1 — Attribute the failover turn to the answering model

The request loop tracks `used_fallback` and `answered_model`. The fallback
callback sets both. The successful turn is cached only when
`not used_fallback`; its cost, statistics, log line and `done` event use
`answered_model`. The initial `meta` event still reports the requested model,
because that is what the visitor asked for.

## Decision 2 — Bound every generated input

- The calculator caps expression length, AST node count, exponent magnitude
  and result size. Ordinary arithmetic is unchanged.
- Web search caps query length and response bytes, reading at most one byte
  past the limit so an oversized body is rejected rather than parsed.
- Local memory files above 8 MiB are treated as absent; a failed atomic write
  removes its temporary file.
- The desktop shell attaches an `error` listener to the spawned killer and a
  callback to `exec`, and keeps at most 32 tracked dev servers, discarding
  the oldest exited ones.

## Decision 3 — Match the fence that was opened

Code-fence detection counted raw three-backtick substrings. A four-backtick
delimiter contains that pattern twice, so a block opened with four backticks
looked balanced. It also meant the stream repair wrote three backticks to close a
four-backtick block, leaving the answer rendered as code forever.

Both implementations now scan line-leading backtick runs and remember the
opening marker. `open_fence_marker()` returns the exact delimiter to append;
the stream repair uses it instead of a hard-coded three backticks. Inline
triple backticks inside code are no longer mistaken for fences.

## Decision 4 — Compare origins, not string prefixes

The desktop window's navigation guard used `url.startsWith(APP_URL)`. With an
app origin of `https://liguijiang.com`, both `https://liguijiang.com.evil.example`
and `https://liguijiang.com@evil.example` start with that string. The guard is
now `isAppOrigin()` in `desktop/electron/navigation.js`, which parses both URLs
and compares origins. Paths on the official site remain allowed; a different
scheme, port or host is refused and opened in the system browser.

The exported `probeRedirect()` now repeats the same host and protocol check
instead of relying on its caller having used `parseDeepLink()` first. A public
helper must not assume its input was validated upstream.

## Decision 5 — Wait for the stream pump

`pump.cancel()` only requests cancellation. The request loop now awaits the
pump with `return_exceptions=True` before recording the turn, except during
`GeneratorExit`: awaiting inside that close path would make the async
generator ignore the close and raise `RuntimeError`.

## Consequences

- A failover answer is never replayed under the primary model's name, and its
  cost is charged at the secondary model's rate.
- Stopping a dev server can no longer terminate the desktop application.
- No single generated expression, search response or memory file can exhaust
  local resources.
- Tests cover each limit and the failover attribution paths.
