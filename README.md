<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/Li-Guijiang/DreamAI@main/assets/brand/hero-900.webp" alt="Dream AI — animated orbital hero" width="900">
</p>

<h1 align="center">Dream AI</h1>

<p align="center">
  <b>A general-purpose agent that thinks, remembers, and works with you</b><br>
  Writing · coding · reasoning · creative work — starting from one sentence
</p>

<p align="center">
  <a href="https://liguijiang.com"><img src="https://img.shields.io/badge/在线体验-liguijiang.com-5b8cff?style=flat-square" alt="Live demo"></a>
  <a href="https://liguijiang.com/download.html"><img src="https://img.shields.io/badge/桌面版-Windows_1.3-7c9cff?style=flat-square" alt="Desktop"></a>
  <a href="./docs/README.md"><img src="https://img.shields.io/badge/文档-索引-9d7cff?style=flat-square" alt="Docs"></a>
</p>

<p align="center">
  <a href="https://github.com/Li-Guijiang/DreamAI/actions/workflows/ci.yml"><img src="https://github.com/Li-Guijiang/DreamAI/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/Li-Guijiang/DreamAI/releases"><img src="https://img.shields.io/github/v/release/Li-Guijiang/DreamAI?sort=semver&style=flat-square" alt="Release"></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-3fb950?style=flat-square" alt="License"></a>
  <a href="./README.md"><img src="https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python"></a>
  <a href="https://github.com/Li-Guijiang/DreamAI/pkgs/container/dream-ai"><img src="https://img.shields.io/badge/container-ghcr.io-2496ed?style=flat-square&logo=docker&logoColor=white" alt="Container"></a>
  <a href="./docs/CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-welcome-2ea043?style=flat-square" alt="PRs"></a>
</p>

<p align="center">
  <sub><a href="./docs/GUIDE.md">Getting started</a> · <a href="./docs/ARCHITECTURE.md">Architecture</a> · <a href="./docs/ROADMAP.md">Roadmap</a> · <a href="./CHANGELOG.md">Changelog</a></sub>
</p>

---

## Contents

1. [About](#1-about)
2. [Three deliverables](#2-three-deliverables)
3. [Screenshots](#3-screenshots)
4. [Capabilities](#4-capabilities)
5. [Architecture](#5-architecture)
6. [Quick start](#6-quick-start)
7. [Commands and configuration](#7-commands-and-configuration)
8. [Roadmap](#8-roadmap)
9. [Repository layout](#9-repository-layout)
10. [Contributing](#10-contributing)

---

## 1. About

**Dream AI** is an open-source general-purpose agent built from scratch. It reasons, remembers, calls tools, and plans multi-step goals — growing, phase by phase, into an assistant that can actually do the work for you.

The project rests on one belief: intelligence should belong to everyone. The code is MIT-licensed, the model backend is replaceable — any OpenAI-compatible endpoint or a local open-source model — and nothing in the core is tied to a vendor.

> **Status: early development (WIP).** Capabilities ship phase by phase; anything described below as planned is not implemented yet. Current progress and acceptance criteria live in the [roadmap](./docs/ROADMAP.md).

Three deliverables share one design language and one set of `DREAMAI_*` conventions:

| Form | Entry point | Version | Best for |
|---|---|---|---|
| Command-line package | `python -m dream_ai` · [`dream_ai/`](./dream_ai) | `0.4.0` | Local scripts, automation, extending the core |
| Web service | <https://liguijiang.com> · [`web/`](./web) | `2.0.0` | Open and use, nothing to install; full cosmic motion system + animated docs at `/docs.html` |
| Windows desktop app | [Download](https://liguijiang.com/download.html) · [`desktop/`](./desktop) | `1.3.0` | Local file workbench, document generation, coding mode, full-access consent mode, in-app update |

The three version numbers are independent by design, not by drift: see the [version cross-reference](./docs/README.md#3-version-cross-reference) and [ADR 0001](./docs/adr/0001-three-deliverables-one-repository.md).

## 2. Three deliverables

| Mode | Behaviour | Best for |
|---|---|---|
| **Chat** | One question, one answer | Writing, Q&A, translation, code snippets |
| **Work** | Drafts a 3–6 step plan, executes it, then summarises | Research, planning, multi-step tasks |
| **Code** (desktop) | Scaffolds a project, writes files, installs dependencies, starts the server; every command asks for approval | Building a small project from zero |

## 3. Screenshots

| Home | Chat |
|---|---|
| ![Home](https://github.com/user-attachments/assets/c07d93e8-915c-4483-9ffc-8d1d67af874e) | ![Chat](https://github.com/user-attachments/assets/5ae723c7-dfa7-49d9-a5ca-61d496ba7bf7) |

| Work mode | Desktop |
|---|---|
| ![Work mode](https://github.com/user-attachments/assets/19f8a9a5-5c2f-4df9-9baf-106059ef4aad) | ![Desktop](https://github.com/user-attachments/assets/0f915957-509b-468f-b919-e2ea893e2446) |

<sub>图片由 GitHub 内置附件托管，避免仓库内图片域名不可达造成空白；若仍在加载，可直接访问 [liguijiang.com](https://liguijiang.com)。</sub>

### A site that moves

<p align="center"><img src="https://cdn.jsdelivr.net/gh/Li-Guijiang/DreamAI@main/assets/brand/banner-web.webp" alt="Animated Dream AI orrery banner" width="720"></p>

The web surface is now a living cosmic interface: a starfield that follows the
pointer, a warp intro, a greeting that types and deletes itself, a terminal
prompt ticker, orbital cards with 3D spotlight, magnetic buttons, click sparks,
page transitions, scroll reveals and reading progress. Every effect can be
switched off in one click or via `prefers-reduced-motion`.

| Motion documentation | Motion download page |
|---|---|
| ![Animated docs page](https://github.com/user-attachments/assets/3ecce2df-f7e1-4967-a6d8-e31054745fdd) | ![Animated download page](https://github.com/user-attachments/assets/c8ca16c1-c293-4379-8412-77c7b365bc39) |

The CLI has its own quieter motion layer: a launch wordmark, typed replies, a
live thinking spinner and `/motion` to turn it off mid-session.

## 4. Capabilities

| Capability | What it does | Phase |
|---|---|---|
| **Replaceable backend** | Any OpenAI-compatible endpoint (OpenAI, DeepSeek, Zhipu, Ollama, LM Studio); the core never assumes a vendor | v0.1 |
| **Multiple key vaults** | Web settings keep a separate key per provider for DeepSeek, OpenAI, 智谱 GLM, Moonshot/Kimi, 通义千问 and OpenRouter; keys stay in the browser | web 2.0 |
| **Agent trace** | Coding mode shows an expandable timeline of plans, files written, commands, exit codes, outputs and repair loops | desktop 1.3 |
| **Full computer access** | Desktop 1.4 “电脑” mode: explicit session consent plus a native confirmation for every command, with an expandable trace | desktop 1.4 |
| **Session memory** | History persisted as JSON and restored on restart; offline placeholder replies are filtered out | v0.2 |
| **Long-term preferences** | `/remember` writes into the system message, so it survives restarts | v0.2 |
| **Tool layer** | Registry with JSON Schema, risk level, and a confirmation gate; calculator, clock, sandboxed file access, web search | v0.3 |
| **Autonomous planning** | think → act → observe → reflect loop with a step budget, retries, approval before protected actions, and a full trace | v0.4 |
| **Streaming** | SSE token streaming on the web, with collapsible reasoning output | web |
| **Document generation** | Export docx / xlsx / pptx / pdf from the desktop app | desktop |
| **Living interface** | Shared web motion engine with a persistent on/off switch, reduced-motion support and a dedicated animated docs page | web 2.0 |
| **Terminal motion** | Launch sequence, typed replies, live spinner, coloured trace, `/motion`, and plain-text fallback for redirected output | v0.4 |
| **Safe by default** | Tools and autonomous actions require explicit approval; file tools stay inside a sandbox directory | v0.3 |

## 5. Architecture

```mermaid
flowchart TB
    subgraph entry["Entry points"]
        CLI["CLI · dream_ai"]
        WEB["Web · FastAPI + SSE"]
        DESK["Desktop · Electron"]
    end

    subgraph core["Core"]
        AGENT["DreamAIAgent<br/>reasoning loop"]
        CONV["Conversation"]
        AUTO["AutonomyEngine<br/>plan · act · trace"]
    end

    subgraph ports["Ports"]
        PROV["LLMProvider"]
        MEM["Memory"]
        TOOL["ToolRegistry"]
    end

    subgraph impl["Implementations"]
        P1["openai_compat"]
        P2["local_echo"]
        M1["InMemory"]
        M2["Persistent JSON"]
        T1["calculator / clock"]
        T2["file_read / file_write"]
        T3["web_search"]
    end

    CLI --> AGENT
    WEB -.->|planned: reuse core| AGENT
    DESK --> WEB
    AGENT --> CONV
    AGENT --> AUTO
    AGENT --> PROV
    CONV --> MEM
    AGENT --> TOOL
    AUTO --> TOOL
    PROV -.-> P1
    PROV -.-> P2
    MEM -.-> M1
    MEM -.-> M2
    TOOL -.-> T1
    TOOL -.-> T2
    TOOL -.-> T3
```

The core depends on three narrow interfaces (`LLMProvider`, `Memory`, `Tool`), so swapping a model, a storage backend, or a tool never requires touching the agent. The web runtime currently has its own FastAPI streaming path (the dashed edge is planned work, not a shipped claim); the desktop app loads the web interface. Layer-by-layer detail and both data flows: [architecture](./docs/ARCHITECTURE.md).

## 6. Identity, memory, and privacy

Dream AI is built and owned by one person, and that fact lives in code rather
than in a prompt somebody edited once: `dream_ai/identity.py` holds the owner
record, the answer style, and the privacy rules, and every surface reads the
prompt it renders.

| Behaviour | Where |
|---|---|
| Who owns / created / founded it | `render_identity_block()`, composed into `DEFAULT_SYSTEM_PROMPT` |
| Answer style (density, terminology, three copy voices) | `render_style_block()` |
| Dossier: school, duties, interests, situation | `render_profile_block()` |
| Contact masking on public surfaces | `mask_contacts()` + `DreamAIAgent.public_surface` |

Three commands are handled locally, before any model call:

```
【查看我的全部档案】   show the dossier and everything appended so far
【更新档案】<text>     append a fact (kept in preferences.json, capped at 200)
【清空档案】           clear appended facts; the built-in identity stays
```

Typing `记住：<text>` captures a fact mid-conversation, and the CLI mirrors the
dossier command as `/profile`. Contact details are deliberately absent from the
system prompt: they are rendered only by the dossier command, and model output on
a public surface passes through `mask_contacts()` before it is shown. See
[ADR 0003](docs/adr/0003-owner-identity-and-personal-memory.md).

## 7. Answer quality

Two things decide how a reply reads: what the prompt asks for, and how the text
reaches the screen. Both are now explicit.

| Layer | What it does | Where |
|---|---|---|
| Reasoning | Fixed shape 理解 / 拆解 / 关键判断 / 自查, written to be read | `render_reasoning_block()` |
| Structure | Conclusion first, summary then expansion, no closing summary | `render_structure_block()` |
| Voice | Colleague tone, alternating sentence length, specifics over 若干 | `render_tone_block()` |
| Banned phrases | Sixteen strings that make text read as machine output | `BANNED_PHRASES` |
| Post-filter | Strips a trailing filler sentence if the model adds one anyway | `strip_filler()` |
| Streaming | 24-character delta coalescing, append-only text nodes | `web/app/llm.py`, `app.js` |
| Thinking panel | Live reasoning, then a collapsed `已思考（用时 X 秒）` line | `app.js`, `app.css` |
| Emoji | At most three, never inside code or a table; enforced after generation | `EMOJI_POLICY`, `limit_emoji()` |
| Turn planning | Question is rated light/standard/deep, then temperature and budget follow | `classify_tier()`, `plan_generation()` |
| History | Newest six turns kept, older ones folded into a digest for pronouns | `compress_history()` |
| Resilience | One retry for 408/425/429/5xx, never after the first token | `stream_with_retry()` |
| Answer shape | Six intents, each with its own outline appended for that turn | `classify_intent()` |
| Input hygiene | A huge paste is cut to head + error lines + tail | `trim_long_input()` |
| Repeats | A rephrased question is asked for a different angle, not the same answer | `is_repeat()` |
| Sampling | `DREAMAI_TOP_P` / `DREAMAI_PRESENCE_PENALTY`, unset by default | `web/app/config.py` |
| Breaker | Opens after N failures, one probe after cooldown, refuses before the first byte | `guard.py` |
| Cache | Exact-match, TTL + LRU, only at temperature ≤ 0.3 | `cache.py` |
| Keep-alive | `: ping` every 12 s while the upstream is silent | `main.py` |
| Tracing | `req_xxxxxxxx` in header and body, one TTFT line per turn | `telemetry.py` |
| Injection | Override attempts harden the prompt and land in the log | `safety.py` |
| Routing | `DREAMAI_MODEL_BY_TIER=light=...,deep=...`, default on a miss | `routing.py` |
| Cost | Per-turn USD from a dated price table; unknown models stay unknown | `pricing.py` |
| Failover | Second upstream, used only before the first token | `DREAMAI_FALLBACK_*` |
| Errors | One retry policy and one user-facing wording per status | `errors.py` |
| Error wording | Key, quota, address and length problems get their own sentence; JSON never reaches the bubble | `final_message()` |
| Local budget | The CLI and the desktop shell size a reply to the question too, via the same tiers | `dream_ai/quality.py` |
| Usage | Requests, per-model tokens and cost, average TTFT, local and blocked traffic | `stats.py`, `/api/usage` |
| Intent mix | Turn counts per question type, so the site's use is visible, not guessed | `byIntent` in `/api/usage` |
| Rate limit contract | `X-RateLimit-Remaining` on every reply, so a client slows down before being refused | `RateLimiter.hit()` |
| Cache off switch | `DREAMAI_CACHE_TTL=0` disables the cache without deleting code | `cache.py` |
| Local folding | Long CLI sessions fold old turns into a digest instead of losing the subject | `compress_history()` |
| Session spend | `/stats` in the CLI: model turns, provider, last tier | `agent.turn_count` |
| Local ledger | Turns, tokens and cost for a CLI session, with its unknowns named | `dream_ai/usage.py`, `last_usage` |
| Cached tokens | Prompt-cache hits reported per model, never added to the prompt twice | `cachedTokens` in `/api/usage` |
| Cache pricing | Cached input billed at its own per-model rate, not one global multiplier | `CACHE_PRICES` |
| Cache marker | Anthropic's system prompt is sent as an ephemeral cache block | `DREAMAI_PROMPT_CACHE` |
| Finish reason | All three streams report why the model stopped, in four shared words | `finish_from_chunk()` |
| Truncation | `done.truncated`, the finish mix and the truncation rate by tier | `/api/usage`, `truncatedByTier` |
| Cache hygiene | A cut-off answer is never cached; cached bytes are reported | `cache.py`, `adapters.py` |
| Retry policy | Timeouts and dropped connections get a status and one retry before the first token | `llm.py`, `errors.py` |
| Slow upstreams | A configurable per-request read timeout, without rebuilding the pool | `DREAMAI_UPSTREAM_READ_TIMEOUT` |
| Breaker probes | Half-open is a real state, and a probe with no answer expires | `guard.py` |
| Durable counters | Optional aggregate-only snapshot; a restart no longer resets the totals | `DREAMAI_USAGE_STATE`, `state_store.py` |
| Config checks | Named, secret-free startup findings on `/api/health` | `validation.py`, `configChecks` |
| Error contract | SSE errors carry `code`, `status` and `retryable` alongside the sentence | `errors.py`, `docs/API.md` |
| Failure propagation | A failed upstream yields an error frame and counts toward the breaker | `main.py`, `tests/test_error_events_route.py` |
| Private cache isolation | Owner answers never enter the shared cache | `main.py`, `owner_auth.py` |
| Daily quota | Free-tier limit is enforced and survives a same-day restart | `main.py`, `snapshot_payload()` |
| Request bounds | Temperature, field lengths and final-message role are validated | `ChatRequest`, `docs/API.md` |
| Price integrity | Non-finite, inverted or orphaned prices are reported at startup | `pricing.check_price_tables()` |
| Stream back-pressure | A bounded queue stops fast upstreams filling memory | `DREAMAI_STREAM_QUEUE_SIZE` |
| Cache memory ceiling | UTF-8 byte budget with LRU eviction, not just an item count | `DREAMAI_CACHE_MAX_BYTES` |
| Log privacy | Failed-turn logs keep the network prefix, not the host | `telemetry.mask_ip()` |
| Bounded model table | Custom ids beyond the cap fold into `byModel.other` | `DREAMAI_MAX_TRACKED_MODELS` |
| Early URL checks | Malformed upstream URLs and overlong prompts are reported at boot | `validation.py`, `configChecks` |
| Admission deadline | Queued requests fail fast with a typed error | `DREAMAI_ADMISSION_TIMEOUT` |
| Counted recovery | Retries, fallbacks and queueing time are measured separately | `on_retry` / `on_fallback`, `/api/usage` |
| Delivery gates | CI checks asset pins, links, anchors and the release manifest | `web/tools/check_site.py` |
| Cache integrity | Expired slots are reclaimed and sampling settings are part of the key | `ResponseCache.prune()`, `make_key()` |
| Expiry jitter | Burst-written answers expire at spread-out times | `DREAMAI_CACHE_TTL_JITTER` |
| Snapshot health | Load status and write failures are published, with periodic flushes | `DREAMAI_USAGE_STATE`, `/api/usage.usageState` |
| Configuration contract | All 44 server settings documented and guarded in CI | `docs/CONFIGURATION.md`, `check_env_docs.py` |
| Metadata guard | Open Graph tags, icons and the four-version map checked in CI | `check_meta.py`, `check_versions.py` |
| Crawler consistency | Sitemap lists every indexable page and is served from one source | `check_sitemap.py`, `docs/VERSIONS.md` |
| Identity boundary | Forwarding headers trusted only from configured proxies | `DREAMAI_TRUSTED_PROXIES`, `docs/SECURITY.md` |
| Real usage | Token counts from all three wire formats, one usage event per stream | `usage_from_chunk()`, `DREAMAI_STREAM_USAGE` |
| Price corrections | `DREAMAI_PRICE_OVERRIDES` fixes a stale price without a release | `pricing.configure_prices()` |
| Provider view | `/api/usage` groups turns per vendor, not just per model | `byProvider` |
| Stream repair | An unclosed code fence gets one final closing delta | `unclosed_fence()` |
| Guarded turns | Injection attempts are graded and never cached | `classify_injection()` |

The same rules exist twice: `dream_ai/identity.py` for the CLI and the desktop
shell, and `web/app/config.py` for the service, which can run without the Python
package. A test walks `BANNED_PHRASES` and fails if either copy loses one.

## 8. Quick start

### 6.1 Command line (three steps)

```bash
git clone https://github.com/Li-Guijiang/DreamAI.git && cd DreamAI
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e . && python -m dream_ai
```

No API key needed to start: Dream AI falls back to **offline demo mode**, where replies come from a placeholder provider — enough to explore the commands and the loop. To connect a real model, copy the sample configuration and fill in your key:

```bash
cp .env.example .env      # Windows: copy .env.example .env
# edit .env: DREAMAI_API_KEY / DREAMAI_BASE_URL / DREAMAI_MODEL
```

Step-by-step installation: [SETUP.md](./docs/SETUP.md). A guided walkthrough: [GUIDE.md](./docs/GUIDE.md).

### 6.2 Container

```bash
docker pull ghcr.io/li-guijiang/dream-ai:latest
docker run -it --rm -e DREAMAI_API_KEY=your-key ghcr.io/li-guijiang/dream-ai:latest
```

`latest` follows `main`; release tags carry the version. Tags, triggers, and how to
confirm an image matches a commit: [docs/CONTAINER.md](./docs/CONTAINER.md).

### 6.3 Web and desktop

```bash
cd web && pip install -r requirements.txt && uvicorn app.main:app --port 8000   # Web
cd desktop && pnpm install && pnpm start                                        # Desktop
```

## 9. Models and keys

Five providers are wired in, each with its own key field. Visitors paste a key in
settings; it stays in their browser and is forwarded per request.

| Provider | Wire format | Default models |
|---|---|---|
| DeepSeek | OpenAI-compatible | `deepseek-chat`, `deepseek-reasoner` |
| OpenAI | OpenAI-compatible | `gpt-4o-mini`, `gpt-4o` |
| Anthropic | `/v1/messages` | `claude-3-5-sonnet-latest`, `claude-3-5-haiku-latest` |
| Google Gemini | `:streamGenerateContent` | `gemini-2.0-flash`, `gemini-1.5-pro` |
| 智谱 GLM | OpenAI-compatible | `glm-4-flash`, `glm-4-plus` |

Adding a vendor is a data change in `web/app/providers.py`; the request shaping and
SSE parsing live in `web/app/adapters.py` and are covered by tests that need no
key or network.

**Custom model ids.** The model field accepts any string, so a gateway that
exposes names this table does not list still works: pick the provider, type the
exact id, paste the key.

## 9. Commands and configuration

<details>
<summary><b>In-chat commands</b> (click to expand)</summary>

| Command | Action |
|---|---|
| `/help` | List every command |
| `/run <objective>` | Run a multi-step autonomous task and print the plan and result |
| `/trace` | Show the plan, step statuses, and full trace of the last task |
| `/tools` | List registered tools with risk level and required arguments |
| `/tool <name> <json>` | Call a tool directly, e.g. `/tool calculator {"expression": "2 * (3 + 4)"}` |
| `/remember <text>` | Store a long-term preference |
| `/memory` | Show remembered preferences |
| `/forget` | Clear all remembered preferences |
| `/motion` | Toggle the terminal launch / typing / spinner effects for this session |
| `/about` | Show backend, tool count, autonomy status, and preference count |
| `/stats` | Show session turns, tokens, cost and truncations |
| `/profile` | Show the owner dossier |
| `/clear` | Clear the current conversation |
| `/quit` · `/exit` | Leave Dream AI |

</details>

<details>
<summary><b>Environment variables</b> (click to expand; full list in <code>.env.example</code>)</summary>

| Variable | Default | Purpose |
|---|---|---|
| `DREAMAI_PROVIDER` | `openai_compat` | Backend type: `openai_compat` or `local` |
| `DREAMAI_BASE_URL` | `https://api.deepseek.com/v1` | Any OpenAI-compatible endpoint |
| `DREAMAI_API_KEY` | empty | Empty switches to offline demo mode |
| `DREAMAI_MODEL` | `deepseek-chat` | Model name |
| `DREAMAI_PERSISTENCE` | `true` | Persist conversation and preferences |
| `DREAMAI_DATA_DIR` | `~/.dream_ai` | Data directory |
| `DREAMAI_TOOLS_ENABLED` | `true` | Master switch for the tool registry |
| `DREAMAI_FILE_ACCESS_ENABLED` | `false` | Sandboxed file read/write |
| `DREAMAI_WEB_SEARCH_ENABLED` | `false` | Web search |
| `DREAMAI_WORKSPACE_DIR` | `<data_dir>/workspace` | File sandbox root |
| `DREAMAI_AUTONOMY_ENABLED` | `true` | Master switch for autonomous mode |
| `DREAMAI_MAX_STEPS` | `10` | Tool-call budget per task |
| `DREAMAI_MAX_RETRIES` | `2` | Extra retries per failed step |
| `DREAMAI_AUTONOMY_VERBOSE` | `false` | Print every phase event live |
| `DREAMAI_ANIMATIONS` | `auto` | Terminal motion: `auto` only in a real TTY, `false` forces plain text |
| `DREAMAI_ANIMATION_SPEED` | `1.0` | Motion speed multiplier (`0.25`–`4.0`) |

</details>

## 8. Roadmap

| Version | Milestone | Goal | Status |
|---|---|---|---|
| `v0.1.0` | Conversation | A working loop through a replaceable backend | Released |
| `v0.2.0` | Memory | Sessions and preferences survive restarts | Released |
| `v0.3.0` | Tools | A safe tool layer with a confirmation gate | Released |
| `v0.4.0` | Autonomy | Multi-step planning with a reviewable trace | Released |
| `web 2.0.0` | Living web surface | Full motion system, animated docs page, accessible motion switch | Live |
| `v1.0.0` | Stable assistant | A reliable general-purpose personal agent | In progress |
| `Future` | Self-hosted | Fully local deployment on open-source models | Planned |

Task lists and acceptance criteria per phase: [ROADMAP.md](./docs/ROADMAP.md).

## 9. Repository layout

```
DreamAI/
├── dream_ai/                  # CLI package (PyPI: dream-ai)
│   ├── cli.py                 # Argument parsing and the chat loop
│   ├── config.py              # Environment → Settings
│   ├── agent_factory.py       # Builds the agent from settings
│   ├── core/                  # Agent and Conversation
│   ├── providers/             # Replaceable model backends
│   ├── memory/                # Sessions, preferences, atomic persistence
│   ├── tools/                 # Registry, built-in tools, call parser
│   ├── autonomy/              # Planner, execution engine, trace models
│   └── ui/                    # Terminal launch / typing / spinner effects
├── web/                       # Web service and static site
│   ├── app/                   # FastAPI (config / streaming client / routes)
│   ├── web/                   # Browser assets
│   ├── deploy/                # nginx and systemd templates
│   ├── tools/                 # Maintenance scripts (see tools/README.md)
│   └── docs/                  # Screenshots used by the documentation
├── desktop/                   # Electron desktop client
│   ├── electron/              # Main process, preload bridge, local tools
│   ├── test/                  # Node tests and E2E helpers
│   └── build/                 # Packaging resources (application icon)
├── docs/                      # Documentation, entry point: docs/README.md
│   └── adr/                   # Architecture Decision Records
├── tests/                     # pytest suite
├── examples/                  # Runnable examples
├── assets/                    # Brand assets (see assets/README.md)
├── .github/workflows/         # CI / Release / PyPI / container
├── Dockerfile                 # Container image definition
├── .editorconfig              # Editor indentation and encoding rules
├── pyproject.toml             # Packaging metadata, dependencies, tool config
├── CHANGELOG.md               # Versioned change history
└── LICENSE                    # MIT
```

## 10. Contributing

Issues, suggestions, and pull requests are welcome. Read the [contributing guide](./docs/CONTRIBUTING.md) and the [code of conduct](./docs/CODE_OF_CONDUCT.md) first; for usage questions start with [SUPPORT.md](./docs/SUPPORT.md), and report vulnerabilities privately as described in [SECURITY.md](./docs/SECURITY.md).

Run the same checks as CI before opening a pull request:

```bash
pytest
ruff check dream_ai tests examples web/app web/tools
ruff format --check dream_ai tests examples web/app web/tools
for file in web/web/assets/js/*.js web/web/sw.js; do node --check "$file"; done
node desktop/test/ci.js
python web/tools/make_downloads.py --check
for tool in check_assets check_site check_env_docs check_docs_index \
            check_meta check_versions check_dom_refs check_sitemap check_copy; do
  python "web/tools/$tool.py" || exit 1
done
```

| Document | Contents |
|---|---|
| [docs/README.md](./docs/README.md) | Index of every document and the version cross-reference |
| [docs/GUIDE.md](./docs/GUIDE.md) | Guided walkthrough: setup, every command, common errors |
| [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) | Layers, module responsibilities, data flow |
| [docs/ROADMAP.md](./docs/ROADMAP.md) | Phase tasks and acceptance criteria |
| [docs/CONTAINER.md](./docs/CONTAINER.md) | Container image, tag scheme, build triggers |
| [docs/SUPPORT.md](./docs/SUPPORT.md) | Self-check order and where to ask for help |
| [web/README.md](./web/README.md) | Web features, API, deployment |
| [desktop/README.md](./desktop/README.md) | Desktop development, packaging, security model |

---

<p align="center">
  <sub>MIT License · Copyright (c) 2026 Li Guijiang · Designed, built and maintained by Li Guijiang</sub><br>
  <sub><i>From a shared dream to a world that understands itself — one step at a time.</i></sub>
</p>
