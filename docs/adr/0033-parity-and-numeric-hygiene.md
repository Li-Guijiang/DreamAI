# 0033 — Parity and numeric hygiene

- **Status:** Accepted
- **Date:** 2026-12-04

## Context

Two classes of defect remained after the earlier boundary rounds.

1. The CLI and the web service keep separate copies of the question-classification
   rules so either can be installed alone. Keyword lists had drifted: the web
   service recognised `启动不了`, `500` and `怎么做`, while the CLI did not.
   The same question therefore received a different answer shape depending on
   the surface. The deep-tier word list had drifted in the same way.
2. Numeric values arriving from timers, providers and configuration were not
   always checked before entering counters. `int(nan)` and `int(inf)` raise;
   `inf` stored as a cost or an admission-wait maximum made the usage snapshot
   non-serialisable. Validation error details and price overrides assumed a
   fixed shape and raised on a malformed one.

A third, smaller defect: the search tool's own "response too large" error was
raised inside a `try` whose `except Exception` rewrote it as a network outage.

## Decision 1 — One shared contract, enforced by parity tests

Keyword lists and thresholds are aligned in both copies. A single parity test
now compares intent classification, intent prompts, quality word lists and
thresholds, plus language and repeat rules, across a table of representative
questions. A future edit to one copy that forgets the other fails CI.

## Decision 2 — Validate at the counter boundary

`UsageStats` gained small typed accessors: `_count()` for token counts,
`_money()` for costs and `_duration()` for timing samples. Each rejects bools,
non-numbers, NaN, Infinity and negatives. A bad sample is ignored rather than
aborting a finished turn; when a cost cannot be trusted the snapshot is marked
`costKnown: false` instead of showing an authoritative-looking infinity.

`validation_reason()` now tolerates a non-dict detail, a non-string `type` and
a non-string `msg`. Price parsing accepts a non-string raw value as empty and
caps the number of override entries at 256.

## Decision 3 — Preserve our own errors

`WebSearchTool._fetch()` re-raises `ToolError` before its broad transport handler.
A size limit failure keeps its precise message; only genuine network or decode
failures are described as unavailable.

## Decision 4 — Bound JSON writes and reader extraction

Persistent writes (session memory, preferences and both owner dossiers) use
`allow_nan=False`. If a value cannot be represented as valid JSON, the write
fails and the previous good file stays intact; a corrupt file can no longer
silently drop every saved turn on the next start.

The link reader caps its extracted fragment list at 20,000 items and the
document title at 200 characters while parsing, rather than collecting an
unbounded list from a 2 MB page and trimming only at the end.

A silent cap is still a surprise: `check_settings()` now emits a warning when
the tier map reaches 64 entries or the price overrides exceed 256, so an
operator sees that later entries were discarded. Console and motion speed
settings use the same NaN-safe fallback as the environment parser.

`docs/CONFIGURATION.md` had described both variables incorrectly: tier names
were documented as `simple/medium/complex` instead of `light/standard/deep`,
and price overrides as a JSON object instead of semicolon-separated
`model=input,output[,cached]` entries in USD per million tokens. The
documentation now matches the parsers.

## Consequences

- A question gets the same answer shape on the web and in the CLI, and a price
  correction is formatted the same way on both surfaces.
- A broken timer or provider cannot make the usage endpoint non-serialisable,
  and a failed write keeps the last valid JSON file.
- Malformed validation details and price configuration degrade to fallbacks;
  a capped tier map or price table is reported at startup rather than silently
  discarding entries.
- Tool errors say what actually happened, and a 2 MB page cannot grow the
  reader's fragment list without bound.
