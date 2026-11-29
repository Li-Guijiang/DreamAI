# 0028 — Argument and cost boundaries

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

Three defects shared one shape: a value that looked harmless was accepted
without a boundary check, and the failure only appeared on an unusual input.

1. `execute_tool(name, confirmed=False, **arguments)` was called with an
   argument dictionary that could contain `confirmed`. Python binds keyword
   arguments before entering the function body, so `TypeError: got multiple
   values for keyword argument` escaped the REPL's handlers and killed the
   session. The same applied to model-generated `<<TOOL>>` blocks and to
   autonomy steps.
2. `estimate_cost()` clamped `prompt_tokens` and `cached` to non-negative
   values but used `completion_tokens` raw. A negative completion count from
   an upstream usage payload reduced the reported cost instead of being
   ignored.
3. When a visitor closed the stream mid-answer, `GeneratorExit` bypassed the
   `CancelledError` handler. The outer `finally` then treated the turn as a
   success: it wrote the half answer into the shared cache, recorded a
   successful turn, and could close a half-open breaker. The pump task's
   `finally: await queue.put(None)` also blocked forever when nobody was
   reading a full queue.

## Decision 1 — Strip reserved keys before expansion

`DreamAIAgent.safe_tool_arguments()` removes `confirmed` from an argument
dictionary before it is expanded with `**`. Three call sites use it: the CLI
`/tool` command, `run_tool_calls()` for model-generated calls, and the
autonomy engine.

The reserved key is dropped, never honoured. A model-supplied argument must
not be able to approve a state-changing tool; confirmation stays with the
caller. The autonomy engine keeps its own inline filter because
`DreamAIAgent` is imported only under `TYPE_CHECKING` there, to avoid a
circular import.

## Decision 2 — Clamp every token count

Both `dream_ai/pricing.py` and `web/app/pricing.py` clamp `completion_tokens`
with `max(0, ...)`. A parity test asserts the two implementations agree for
negative counts and that no result is negative.

## Decision 3 — Treat disconnect as cancellation

`event_stream()` gained `except GeneratorExit: cancelled = True; raise`. The
existing `if not failed and not cancelled` guard then prevents the `done`
event, the cache write, the success record and the breaker transition.

The pump sentinel uses `put_nowait(None)`; a full queue means the request loop
is gone, so the sentinel is no longer needed. The task exits instead of
blocking.

## Consequences

- A malformed tool argument can no longer terminate the CLI session.
- A bad upstream usage field cannot lower the reported cost.
- A visitor leaving early cannot leave a truncated answer in the shared cache
  or falsely end an incident.
- Tests cover the reserved-key path, the negative-cost path and the
  disconnect guards.
