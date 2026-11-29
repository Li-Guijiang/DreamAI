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

## Decision 4 — Bound operator-supplied and stored values

Three more inputs lacked upper bounds:

- `DREAMAI_MAX_STEPS` and `DREAMAI_MAX_RETRIES` were parsed as positive
  integers with no ceiling. A typo could turn one autonomous run into a very
  long bill. Both are now capped (100 and 20) and the CLI prints the names of
  any capped settings at startup via `Settings.clamped_fields`.
- `OwnerProfile.from_dict()` accepted any age and any number of notes from a
  hand-edited dossier, all of which entered the model prompt. Age is capped at
  150; notes are capped at 80 entries of 1200 characters. Both the CLI and web
  parsers apply the same limits, with a parity test.
- `compress_history(..., keep_turns=0)` used `messages[-0:]`, which is the
  whole list rather than an empty tail. Zero now digests the whole history and
  keeps nothing, in both implementations.

Pydantic validation errors with unmapped types returned English parser text to
a Chinese reader. The common parsing types now have Chinese phrases, and an
unknown English message falls back to `字段不合法` instead of being shown.

## Decision 5 — Read paths must roll over too

`/api/usage` and `/api/health` read `_daily_state` directly. The counter only
rolled over when a chat spent it, so the morning after, both endpoints showed
zero remaining quota until somebody tried to chat. `daily_snapshot()` now
returns today's numbers as a copy; both endpoints use it, and the internal
`warned` flag no longer leaks through the API.

The session usage ledger had no per-model table ceiling while the web service
caps at 64 names. A session that switches models repeatedly now folds extra
names into `other`, matching the server. A parity test locks the two limits and
the overflow bucket name together.

## Consequences

- A malformed tool argument can no longer terminate the CLI session.
- A bad upstream usage field cannot lower the reported cost.
- A visitor leaving early cannot leave a truncated answer in the shared cache
  or falsely end an incident.
- Capped settings are visible instead of silently changed.
- A corrupted dossier cannot inject unbounded text into a prompt.
- Tests cover each boundary and the parity between the two implementations.
