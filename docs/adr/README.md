# Architecture Decision Records (ADR)

<p align="center"><img src="https://cdn.jsdelivr.net/gh/Li-Guijiang/DreamAI@main/assets/brand/banner-docs.webp" alt="Animated Dream AI documentation banner" width="720"></p>

<sub>[Back to the documentation index](../README.md)</sub>

This folder stores short, dated records of important architecture decisions.

Each ADR answers: what was decided, why, and what alternatives were rejected.
New decisions should be added as numbered Markdown files, e.g.
`0015-the-next-decision.md`, and listed in the table below.

| # | Decision |
|---|---|
| [0001](./0001-three-deliverables-one-repository.md) | Three deliverables, one repository |
| [0002](./0002-version-check-and-install-detection.md) | Version checks, in-app updates, install detection |
| [0003](./0003-owner-identity-and-personal-memory.md) | Owner identity, personal memory, and privacy boundaries |
| [0004](./0004-answer-quality-and-reasoning.md) | Answer quality: reasoning, structure, and a natural voice |
| [0005](./0005-reply-planning-and-resilience.md) | Reply quality: plan the turn, keep the context, survive a bad minute |
| [0006](./0006-answer-shape-and-input-hygiene.md) | Answer shape: classify the question, clean the input, notice repeats |
| [0007](./0007-serving-behaviour.md) | Serving behaviour: fail fast, repeat free, stay connected |
| [0008](./0008-routing-cost-and-failover.md) | Routing, money and the second upstream |
| [0009](./0009-usage-accounting.md) | Counting the service: what each number means |
| [0010](./0010-local-reply-sizing.md) | Local reply sizing: the same question gets the same room |
| [0011](./0011-local-parity.md) | Local parity: fold history, follow language, keep both copies honest |
| [0012](./0012-usage-accounting.md) | Usage accounting: ask, parse, emit, and price once |
| [0013](./0013-streaming-integrity.md) | Streaming integrity: repair the last byte, not the whole reply |
| [0014](./0014-cache-aware-accounting.md) | Cache-aware accounting: the same tokens, the right price |
| [0015](./0015-finishing-a-stream.md) | Finishing a stream: know why it stopped |
| [0016](./0016-recovery-and-continuity.md) | Recovery and continuity: bad minutes and restarts |
| [0017](./0017-config-checks-and-error-contract.md) | Startup checks, a typed error contract, and failures that arrive |
| [0018](./0018-quota-continuity-and-input-boundaries.md) | Quota continuity and input boundaries |
| [0019](./0019-backpressure-memory-and-log-privacy.md) | Back-pressure, a real memory ceiling, and network-only logs |
| [0020](./0020-bounded-counters-and-early-config-checks.md) | Bounded counters and configuration errors found at boot |
| [0021](./0021-request-lifecycle-observability.md) | Heartbeats, admission deadlines and counted recovery |
| [0022](./0022-delivery-consistency-gates.md) | Delivery consistency gates |
| [0023](./0023-cache-and-snapshot-integrity.md) | Cache and snapshot integrity |
| [0024](./0024-configuration-contracts.md) | Configuration contracts |
| [0025](./0025-metadata-and-version-integrity.md) | Metadata and version integrity |
| [0026](./0026-dom-selector-integrity.md) | DOM selector integrity |
| [0027](./0027-crawler-and-client-identity.md) | Crawler files and client identity |
| [0028](./0028-argument-and-cost-boundaries.md) | Argument and cost boundaries |
| [0029](./0029-failover-and-tool-resource-bounds.md) | Failover and tool resource bounds |
| [0030](./0030-untrusted-numbers-and-inputs.md) | Untrusted numbers and inputs |
| [0031](./0031-lifecycle-and-malformed-state.md) | Lifecycle and malformed state |
| [0032](./0032-desktop-and-browser-boundaries.md) | Desktop and browser boundaries |
| [0033](./0033-parity-and-numeric-hygiene.md) | Parity and numeric hygiene |
| [0034](./0034-auth-privacy-and-log-integrity.md) | Auth, privacy and log integrity |
| [0035](./0035-concurrency-windows-and-input-ceilings.md) | Concurrency windows and input ceilings |
| [0036](./0036-cost-honesty-and-wire-safety.md) | Cost honesty, wire safety and startup validation |
| [0037](./0037-contracts-under-odd-input.md) | Contracts held under odd input |
| [0038](./0038-ipc-boundaries-and-silent-failures.md) | IPC boundaries and silent failures |
| [0039](./0039-two-budgets-and-a-digest.md) | Two budgets and a digest |
| [0040](./0040-cache-lifetime-contrast-and-deployment-checks.md) | Cache lifetime, contrast and deployment checks |
| [0041](./0041-announcements-and-focus.md) | Announcements and focus |
| [0042](./0042-workflow-checks-from-mature-projects.md) | Workflow checks from mature projects |
| [0043](./0043-command-docs-contract.md) | Command documentation contract |
| [0044](./0044-workflow-configuration-guard.md) | Workflow configuration guard |
