# 0036 — Cost honesty, wire safety and startup validation

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

Round five bounded what arrives from upstream and what the limiter tracks.
This round covered three places where a small flaw is expensive: the money
number shown to the visitor, the JSON body actually sent on the wire, and the
values an operator puts in the environment.

1. `estimate_cost` zeroed a non-finite token count and then returned a
   confident, understated price. `format_cost` already knows how to render an
   unknown value; the estimate just never used it.
2. Two copies of the estimate disagreed on the fix: the web zeroed the count,
   the SDK did too. Changing one alone broke the parity test, which is the
   contract that keeps both surfaces telling the same story.
3. `build_request` passed `temperature`, `top_p` and `presence_penalty`
   straight into the payload. A `NaN` there is serialised by `json.dumps` as
   the bare token `NaN`, which is invalid JSON: the vendor rejects the whole
   request with a 400 that says nothing about the cause. Gemini was the visible
   case (`generationConfig.temperature: NaN`), but all three shapes were
   affected.
4. A `max_tokens` of zero was forwarded verbatim; no vendor accepts it.
5. `check_base_url` accepted `https://host:99999999`, a port `urlparse` allows
   and a socket does not.
6. `reply_budget` in the SDK raised `OverflowError` on an infinite base and
   `ValueError` on `NaN`, because both reached `int()`.
7. `tier_params` returned a `NaN` temperature unchanged, since `max(nan, 0.5)`
   is `nan`.
8. `classify_tier` checked "short question" before "strong vocabulary", so
   `设计一个分布式系统架构` (11 characters, two strong words) was rated
   `light`: 768 tokens and a hint telling the model to answer in one or two
   sentences.
9. `/run` followed by a tab was not recognised as the autonomous command, and
   the objective was split on a plain space, so `/run<TAB>objective` fell
   through to chat with the literal command as the message.
10. `sanitizeName` in the desktop document writer kept C0/C1 controls and bidi
    overrides, so a generated file could display an extension it did not have.
11. The file tools accepted a NUL, a Windows device name (`CON` writes to the
    console, not to a file) and a 300-character path segment.
12. `ToolRegistry.register` accepted an empty, whitespace-padded or
    over-200-character name. The parser trims and rejects blank names, so those
    tools were registered and unreachable.
13. The autonomy summary pasted a tool result inline; a multi-line file broke
    the numbered list.
14. `dedupe_messages` and `build_digest` raised on `None` while every text
    helper in the same module tolerated it.
15. `findDeepLink` threw `TypeError` when argv was not an array.
16. `prepare_messages` sliced the history to `max_history_messages` *before*
    calling `compress_history`, so every turn beyond the count window was
    discarded with no digest — the exact silent loss the function's own
    docstring says it fixed. A 200-turn conversation kept 30 and told the model
    nothing about the other 170.
17. `sse()` sanitised non-finite floats but passed any other unsupported value
    (bytes, a set, a custom object) to `json.dumps`, which raised `TypeError`
    inside the streaming generator and broke the reply. The fallback also used
    the default repr, leaking a heap address to the client.
18. The calculator let `ZeroDivisionError`, a complex result and an infinite
    value escape: the first two aborted an autonomous run as unhandled
    exceptions, and `1e400` printed `= inf` as if it were arithmetic.
19. `findDeepLink`, `dedupe_messages` and `build_digest` raised on a shape they
    could simply treat as empty.

## Decision

- An unknown cost is `None`, rendered as `unknown` — never a number computed
  from data the service could not read. Both copies change together and the
  parity test states the new contract.
- Sampling values are sanitised once in `build_request`, for every provider:
  a non-finite value is omitted from the body, and a non-positive budget falls
  back to the default. A payload that cannot be serialised with
  `allow_nan=False` must not exist.
- Startup validation checks what a socket checks: a port outside 1-65535 is
  reported before the first request.
- Tier classification asks "is there a real subject beside the strong word?"
  rather than counting characters.
- Registration, file paths and tool names validate at the boundary they cross.
- A digest for the turns beyond a cap is computed, not skipped, and every SSE
  frame is made encodable before it is written.
- Every tool that reports a failure reports it as `ToolError`: an arithmetic
  failure is a tool result, not an exception that aborts the run.
- Two new guards: every example must be named in the setup guide, and a
  declared table-of-contents count must match the entries listed.

## Consequences

- The number under an answer is either correct or visibly `unknown`.
- No request body carries an invalid JSON token, so a corrupt sampling value
  cannot turn into an unexplained 400.
- A short, substantive design question gets the room it needs.
- A long conversation keeps its subject even when the window is capped, and no
  stream frame can fail to serialise.
- A misconfigured port, an unreachable tool name or an unusable path is named
  at startup rather than at the first use.

## Verification

```bash
pytest tests/test_pricing.py tests/test_price_parity.py tests/test_adapters.py
pytest tests/test_quality.py tests/test_tier_parity.py tests/test_url_validation.py
pytest tests/test_cli_command_matching.py tests/test_tools.py tests/test_autonomy.py
pytest tests/test_docs_index.py tests/test_site_check.py tests/test_examples_run.py
node desktop/test/ci.js
```
