# 0037 — Contracts held under odd input, and the guards that keep them

- **Status:** Accepted
- **Date:** 2026-12-08

## Context

Rounds 0035 and 0036 looked for specific classes of failure. This round started
from the opposite end: run malformed data and odd values through the code and
see what breaks, then ask whether the break is a boundary that should exist.

What the probes found:

1. `finish_from_chunk` read `choices[0]` and `candidates[0]` after only a
   truthiness check. A chunk whose `choices` was a dict, a number or a bool
   raised `KeyError`/`TypeError` inside the stream loop — a malformed upstream
   frame could end a reply. `parse_chunk` already used `_as_list`; the finish and
   usage readers did not.
2. `RateLimiter(limit=...)`, `ResponseCache(max_items=...)` and
   `CircuitBreaker(threshold=...)` each documented that they clamp a bad setting,
   and each called `max()`/`int()` on the raw value first: `int("x")`,
   `int(inf)` and `max(1, None)` all raise before the clamp can run.
3. `RuleBasedPlanner.decompose(None)` raised `AttributeError` on `.lower()`.
4. `decompose("算一下 2+3")` produced a conversation step, not a calculator
   step: the keyword list held 计算 but not the ordinary 算.
5. `InMemorySessionMemory.append("user", None)` and
   `PreferenceMemory.remember(None)` raised `AttributeError` where the same
   modules raise a documented `DreamAIError` for `""`.
6. `format_cost("x")` raised `TypeError`; the documented answer for a value that
   is not a number is "unknown".
7. The CLI matched `/tool` and `/remember` with a bare `startswith`, so
   `/rememberxyz hi` recorded "hi" as a preference instead of being an unknown
   command. `/run` had been fixed for exactly this in 0036; two siblings were
   missed.
8. `local-tools.js` kept its own `sanitizeFilename`, which never received the
   0036 control-character and bidi fix applied to `documents.js`.
9. `state.abort` was cleared unconditionally in every flow's `finally`, so a
   finishing flow could unhook a running one's 停止 button.
10. The SDK sent a repeated user turn to the model twice; the web had deduped
    since 0006.

## Decision

- A reader of upstream data validates the container before indexing it. The
  `_as_list`/`_as_dict` helpers already existed; every subscript site now uses
  them.
- Numeric "clamping" goes through `web/app/coerce.py`, which takes the value
  first and the fallback second, so `as_count(value, default=…, minimum=…)` reads
  as the intent and cannot raise before clamping.
- A refusal is the module's own error type. `AttributeError` from a `.strip()` on
  a non-string is a bug in the boundary, not an error message.
- Command matching requires the exact command or a whitespace boundary, in one
  helper shared by every command.
- Two copies of the same rule are a defect waiting to happen: the sanitisers are
  now checked against each other by a test that runs in the desktop CI.
- A shared slot is released only by the flow that owns it.
- The SDK dedupes, like the web, before the history is compressed.

## Consequences

- A vendor that sends a malformed frame gets an ignored frame, not an aborted
  reply.
- A misconfigured limit, cache size or breaker threshold degrades to a working
  default instead of an exception at startup.
- `算一下 2+3` reaches the calculator, and a typo like `/rememberxyz` is an
  unknown command.
- A finished flow cannot disable the stop button of the one still running.
- The two filename sanitisers cannot drift apart again without a failing test.

## Verification

```bash
pytest tests/test_adapter_fuzz.py tests/test_coerce.py tests/test_planner.py
pytest tests/test_memory_persistence.py tests/test_price_parity.py
pytest tests/test_cli_command_matching.py tests/test_quality.py
pytest tests/test_frontend_abort_slot.py tests/test_history_pipeline.py
pytest tests/test_ttft_samples.py tests/test_doc_links.py tests/test_adr_front_matter.py
node desktop/test/ci.js
```
