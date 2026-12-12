# Security

Dream AI is designed so the model never receives secrets it does not need, and the
desktop app can only touch what the user explicitly selected.

## API keys

- The site's free-model key lives only in the server environment (`.env`, mode 600) and never reaches the browser.
- A user's DeepSeek key is entered in the browser, kept in `localStorage`, and forwarded per request only to the Dream AI API. It is not logged, stored server-side or written to disk.
- Logs intentionally record request metadata (IP, upstream kind, failure reason) and never prompt content or keys.

## Link reader (`/api/read`)

- Only `http` / `https`, ports 80 / 443.
- Hostnames are resolved first; loopback, private, link-local, reserved and multicast addresses are rejected.
- Redirects are followed manually and re-validated; usernames/passwords in URLs are rejected.
- Responses are capped at 2 MB / 20k characters and limited to text/html or text/plain.
- Per-IP rate limit: 20 requests / 10 minutes.

## Web hardening

- CSP: `default-src 'self'`, no inline scripts/styles.
- `X-Content-Type-Options`, `X-Frame-Options: DENY`, HSTS, Referrer-Policy.
- Per-IP sliding-window rate limit, global daily free budget, input size limits.
- Request bodies over 512 KB are rejected before parsing.

## Forwarding headers and rate limits

`X-Forwarded-For`, `X-Real-IP` and `X-Forwarded-Proto` are ignored unless the
peer that opened the connection is listed in `DREAMAI_TRUSTED_PROXIES`. The
default is empty, which is correct for a directly exposed server: a caller
cannot invent a new identity per request to escape the limiters, or forge
`X-Forwarded-Proto: http` to strip the `Secure` flag from the owner cookie.

Deployments behind a reverse proxy must set the proxy's address or CIDR range:

```bash
DREAMAI_TRUSTED_PROXIES=127.0.0.1,10.0.0.0/8
```

Only the proxy's own address belongs here, not the addresses of visitors.
When unset behind a proxy, all visitors share the proxy's single rate-limit
bucket.

Even from a trusted proxy, the forwarded value is re-validated: `X-Real-IP`
and the first `X-Forwarded-For` entry must parse as an IP literal, otherwise
the direct peer address is used. `X-Forwarded-Proto` is accepted only as
`http` or `https` (case-insensitive). Values such as `unknown` or
`1.2.3.4:5678` cannot become rate-limit keys.

## Desktop boundaries

- `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`.
- The artifact preview iframe uses `sandbox="allow-scripts"` only. Without
  `allow-same-origin`, script inside a model-rendered SVG or HTML preview runs
  in an opaque origin and cannot read the BYOK key from `localStorage`. Forms,
  modals and popups are not granted, and a build check fails if any of them or
  `allow-same-origin` is added back.
- The service worker never caches `/api/` responses or `/downloads/` installers.
- The preload exposes a fixed IPC surface; no `fs`, `child_process` or shell access.
- Local tools can only touch the workspace chosen through a native dialog.
- Documents are written only to `<workspace>/Dream AI 文档`; coding projects only to `<workspace>/Dream AI 项目`.
- Coding commands use a safe-prefix whitelist; destructive patterns always require a native confirmation dialog.
- Every command is appended to `dreamai-commands.log` inside the project.
- Dev servers are tracked and killed on app quit; the user can stop them at any time.
- The window refuses to navigate away from the official site; external links go to the system browser.
- Navigation is checked by comparing parsed URL origins, not string prefixes:
  `https://liguijiang.com.evil.example` and `https://liguijiang.com@evil.example`
  are both refused. Setting `DREAMAI_URL` changes the accepted origin.

## Local file and tool boundaries

The CLI's session and preference files, and the owner dossier on both surfaces,
are treated as untrusted input on load. Invalid shapes are skipped rather than
aborting startup; profile files larger than 1 MiB are not read. The file tools
confine paths to the configured workspace and cap reads at 2,000 characters
and writes at 1,000,000 characters. Tool arguments named `name` or `confirmed`
are dropped before the call, so model output cannot select a different tool or
approve its own state change.

A path is also refused when it carries a control character (a NUL makes `open`
raise an opaque error), names a Windows device (`CON` writes to the console, not
to a file) or has a segment longer than 255 characters. A tool name that a model
reply could never spell — blank, padded or containing whitespace — is refused at
registration rather than registering an unreachable tool.

The desktop preload bridge validates IPC payloads at the entry point: a null
update manifest, a malformed installer name or a non-string file name produces
a validation error rather than a native TypeError in the main process. An
installer URL must resolve under `/downloads/` on the configured host, so a
relative name with `../` cannot redirect the download.

Generated file names keep neither control characters nor bidi overrides, in both
desktop writers (`documents.js` and `local-tools.js`); a test compares the two so
one cannot be fixed without the other. Replies and tool names are still the only
inputs a model can influence, so those two are where the checks matter most.

## Load and volume boundaries

The rate limiter, circuit breaker and stream queue clamp their constructor
inputs, so a zero limit, an infinite cooldown or a zero queue size cannot turn
a refusal into a 500 or silently remove the limit. Addresses are canonicalised
before they become limiter keys, and IPv4-mapped IPv6 addresses are masked as
IPv4 in logs.

One streamed reply is capped at 400,000 characters and one reply may request at
most eight tool calls; a provider or model that ignores its budget cannot grow
a single turn without bound.

## Authentication and contact boundaries

Owner token and cookie verification compare UTF-8 bytes, so any non-ASCII or
malformed value returns `False` instead of raising. Phone masking and leak
detection share one digit-bounded pattern; a longer number is left intact
rather than partly redacted.

Every dossier and preference list that reaches the model prompt is capped, and
a persisted session restores at most 200 turns. Structured log fields fold
control characters, so a value from a model or an upstream cannot forge a
second log line.

## Numeric and shape boundaries

Upstream token counts, costs and timing samples are validated before they enter
the usage counters. Non-finite values are ignored or marked incomplete rather
than aborting a turn; SSE frames replace them with `null` so every frame is
strict JSON. Persisted files are written with `allow_nan=False`, keeping the
last valid snapshot when a write would produce invalid JSON.

Model-per-tier and price-override configuration are capped at 64 and 256
entries respectively, preventing a malformed environment value from widening
the routing or billing surface.

## Data location

| Data | Where |
| --- | --- |
| Conversations, memory, knowledge base, prompts, usage | Browser / Electron `localStorage` |
| Generated documents | Workspace `Dream AI 文档` |
| Coding projects | Workspace `Dream AI 项目` |
| API keys (BYOK) | Browser `localStorage` only |

## Reporting

Please open a private security advisory on GitHub or email the maintainer instead of
filing a public issue for vulnerabilities. Include reproduction steps and impact.
