# 0035 — Concurrency windows and input ceilings

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

Previous rounds hardened numbers on the way into counters, and strings on the
way into authentication and logs. This round covered the parts that only fail
under load or under a hostile upstream: the limiter, the breaker, the stream
pipeline, and the tools a single reply may invoke.

1. `RateLimiter(limit=0)` raised `IndexError`: with an empty bucket the
   "over the limit" branch read `bucket[0]`. Config clamped the value to 1, but
   the class is reusable and the failure surfaced as a 500 instead of a refusal.
2. `CircuitBreaker(cooldown=inf)` never recovered: `clock() - opened_at` can
   never reach infinity, so no probe was ever allowed. A config that overflowed
   to infinity would have wedged the site permanently.
3. `stream_with_retry(attempts=0)` yielded nothing at all — a blank answer with
   no error and no breaker feedback, because `range(1, 0 + 1)` is empty.
4. `retry_delay(delay=inf)` asked for an infinite sleep.
5. `coalesce(max_chars=inf)` raised `OverflowError` from `int(inf)`.
6. `stream_queue()` passed `maxsize=0`, which `asyncio.Queue` treats as
   unbounded — silently cancelling the back-pressure the helper promises.
7. Nothing capped the total length of one streamed reply. A provider ignoring
   `max_tokens` can stream without end; the bounded queue only helps a slow
   reader, and a fast reader drains it.
8. `parse_tool_calls()` returned every block it found. One reply with a
   thousand blocks meant a thousand subprocesses or file writes.
9. `parse_tier_map()` and the injection helpers raised `AttributeError` /
   `TypeError` on non-string input.
10. `read_json()` accepted `NaN` tokens while `write_json_atomic()` refused to
    write them.
11. `mask_ip()` logged an IPv4-mapped IPv6 address (`::ffff:1.2.3.4`) whole: the
    IPv6 branch keeps only a prefix, and this form has an empty first group, so
    it fell through unmasked.
12. `client_ip()` did not canonicalise addresses, so two spellings of one IPv6
    address became two rate-limiter buckets.
13. `documents.js` `sanitizeName()` removed the characters Windows rejects but
    kept control characters and bidi overrides. `报表\u202Etxt.exe` displays as
    `报表xet.exe` while being an `.exe`, and `\u0000` produces a name Windows
    cannot create.

## Decision

- Clamp constructor inputs at the boundary, as `ResponseCache` already does:
  a non-positive limit becomes one, a non-finite cooldown the default, a
  non-positive queue size one.
- Treat a non-finite threshold or delay as "no cap" / "no wait" rather than
  letting it reach `int()` or `asyncio.sleep()`.
- Cap one assembled reply at 400k characters and finish the stream with
  `finish=length`, so the client knows it was cut short.
- Cap one reply at eight tool calls and raise a clear error beyond that; the
  model is told to split the work.
- Canonicalise IPv4-mapped addresses before they reach a log line or a limiter
  key.
- Parse stored JSON strictly on both the write and the read side.

## Consequences

- A misconfigured limit, cooldown, retry count or queue size degrades to a
  usable value instead of a 500 or a silently empty answer.
- A runaway upstream cannot grow one reply, and a runaway model cannot trigger
  an unbounded number of tool runs.
- Logs no longer contain a full client address hidden inside a mapped IPv6 form,
  and one client cannot hold two buckets.
- `docs`-level guardrails gained two checks: the about-panel version fallback
  must match the server, and every form control must have an accessible name.
- Document names strip C0/C1 controls and bidi overrides, so a generated file
  cannot display an extension it does not have.

## Verification

```bash
pytest tests/test_rate_limiter.py tests/test_guard.py tests/test_stream_retry.py
pytest tests/test_stream_coalesce.py tests/test_stream_backpressure.py
pytest tests/test_stream_output_cap.py tests/test_peer_headers.py
pytest tests/test_ip_masking.py tests/test_tools.py tests/test_site_check.py
pytest tests/test_version_map.py
```
