# 0031 — Lifecycle and malformed state

- **Status:** Accepted
- **Date:** 2026-12-02

## Context

Several components assumed that an object handed to them was fresh and that a
file or response had the shape their writer produced. Neither assumption holds
in practice.

1. `AutonomyEngine.run()` executed the caller's `PlanStep` objects in place.
   Reusing a plan for a second attempt kept `attempts`, `status` and
   `observation` from the first run: the retry executed zero actions yet still
   reported the earlier failure.
2. `safe_tool_arguments()` advertised dropping reserved names but removed only
   `confirmed`. A model-supplied argument named `name` collided with
   `execute_tool`'s own parameter at the `**` call site, raising an unhandled
   `TypeError` that aborted the whole autonomous run.
3. `file_read` read the entire file into memory before truncating to 2000
   characters; a multi-gigabyte file could exhaust the process. `file_write`
   had no output ceiling at all.
4. Web search forwarded a 2 MB abstract to the model as one tool result.
5. `PersistentSessionMemory._restore()`, `PreferenceMemory._load()` and both
   `OwnerProfile` loaders assumed valid JSON shapes. Truncated, hand-edited or
   foreign-version files raised `AttributeError` during startup. Preference and
   profile files also had no size ceiling, so a hostile file could be parsed
   into memory wholesale.
6. `OpenAICompatProvider.generate()` read `response.choices[0]` directly even
   though the adjacent usage helper accepted plain dicts. A dict response or an
   empty choices list raised `AttributeError` / `IndexError`.
7. `parse_chunk()` called `.get()` on `choices[0]`, Anthropic's `delta`, and
   Google's candidates and parts without checking their types. One malformed
   SSE chunk could raise `AttributeError` outside the `ValueError` handler and
   kill a stream.

## Decision 1 — Execution starts from a clean state

`AutonomyEngine.run()` copies each incoming step and resets `status`,
`attempts`, `observation`, `error` and `reflection`. The caller's plan is never
mutated, so a second run executes the same work again. The result carries the
fresh steps.

## Decision 2 — Drop every reserved argument in one place

`_RESERVED_TOOL_ARGUMENTS = {"name", "confirmed"}` is applied by
`DreamAIAgent.safe_tool_arguments()`. The engine calls that method rather than
maintaining a second filter, so the two paths cannot drift again.

## Decision 3 — Bound generated data at the tool boundary

- `file_read` uses text-mode `read(n)` to fetch one extra character; it never
  loads the whole file. `file_write` caps content at 1,000,000 characters.
- Web search caps the abstract at 800 characters and each topic at 200, and
  ignores a `RelatedTopics` value that is not a list.

## Decision 4 — Treat loaded files and responses as untrusted

Session history and preferences check the JSON container and every element's
type before use, skip invalid entries, and cap loaded preferences at the same
`MAX_NOTES` used for new writes. Both owner-profile loaders refuse files larger
than 1 MiB.

The hosted provider reads choices through a shape-agnostic accessor and turns
an empty list or a missing message into `ProviderError`. The three SSE wire
formats in `parse_chunk()` route every upstream value through `_as_dict()` or
`_as_list()` before calling methods on it; bad siblings are skipped while
valid content is kept.

## Decision 5 — Bound tool calls and animation settings

`MAX_TOOL_CALL_CHARS` (64 KiB) caps both a parsed `<<TOOL ...>>` payload and the
arguments typed after `/tool`. A malformed reply or a pasted blob is rejected
before `json.loads()` builds a large object graph.

`MotionSettings.from_values()` now treats a non-finite speed as unset rather
than letting every comparison against `NaN` fail and produce the 4.0 upper
bound. This is the same rule already applied to the environment parser, now
enforced at the public helper as well.

`format_turn_log()` folds whitespace and control characters in every string
field before assembling its `key=value` line. An upstream-supplied field
containing a newline could otherwise forge a second log entry and corrupt the
turn statistics derived from that file.

`DREAMAI_TRUSTED_PROXIES` is capped at 64 entries of at most 128 characters.
Every request walks this allowlist, so an unbounded environment value would
turn a cheap IP check into a linear scan.

## Consequences

- A retried plan runs again; reserved model arguments and malformed chunks
  become recorded failures or skipped items instead of unhandled exceptions.
- No single file, abstract or tool argument can exhaust memory or disk.
- A damaged local file can no longer make the CLI fail to start.
- Tests cover lifecycle reuse, each file shape, the provider's dict and empty
  responses, and malformed chunks on all three wire formats.
