# 0034 — Auth, privacy and log integrity

- **Status:** Accepted
- **Date:** 2026-12-05

## Context

The previous round hardened numeric boundaries. This round focused on two
surfaces that accept attacker-controlled strings but had no tests: owner
authentication and contact masking.

1. `hmac.compare_digest` on Python `str` rejects non-ASCII when the two values
   have the same length. A visitor sending `【主人验证】中文令牌` triggered a
   `TypeError` and a 500. The owner cookie's signature check had the same
   problem with a 64-character non-ASCII signature.
2. The phone regex `1[3-9]\d{9}` had no digit boundaries. A 12-digit number was
   partly masked, leaving its tail visible, while `leaks_contact()` insisted
   the answer was still unsafe.
3. `OwnerProfile.from_dict()` capped only `notes`; `interests` and `situation`
   were rendered into the model prompt without a limit. A 1 MB dossier could
   hold tens of thousands of short strings.
4. `render_profile()` printed a WeChat id only in the `phone` branch; a dossier
   with a WeChat id and no phone silently dropped that contact.
5. `format_breaker_log()` interpolated raw dict values, so a newline in a
   field could start a forged second log line. `format_turn_log()` printed
   `nan`/`inf` for broken timers.
6. `error_code()` and `is_retryable()` used set membership on a status that is
   annotated as `int` but can arrive as a list or dict from a malformed payload.
7. `state_store.json.loads()` accepted bare `NaN` tokens, so a hand-edited
   snapshot could be described as valid.
8. `dedupe_sentences()` removed the whitespace along with a repeated English
   sentence, gluing "How are you?Fine." together. The web and CLI copies of
   the function had both drifted from the intended behaviour.

## Decision

- Compare authentication values as UTF-8 bytes. Any non-ASCII or malformed
  token/signature returns `False`; it never raises.
- Require digit boundaries around phone numbers in both masking and detection.
- Cap every dossier list that reaches the prompt at the same item and character
  limits on both surfaces.
- Render `wechat` as its own contact entry on both surfaces.
- Fold control characters in every dynamic log field and show `n/a` for a
  non-finite timing. One log call writes exactly one line.
- Treat any non-int status as an unclassified upstream failure.
- Parse snapshots with strict JSON; `NaN` and `Infinity` are corrupt.
- Keep the separator when dropping a repeated sentence, and lock the two
  `dedupe_sentences()` copies with a parity test.

## Consequences

- Visitor-supplied Unicode cannot turn an auth or error path into a 500.
- A longer number is neither partly redacted nor reported as a leak; masking
  and the safety gate agree on what a phone number is.
- A corrupted dossier cannot inject an unbounded prompt, and a standalone
  WeChat id survives rendering.
- Logs cannot be forged through a field value, and error payloads cannot be
  broken by a malformed status.
- The sentence deduplication on both surfaces is covered and identical.
