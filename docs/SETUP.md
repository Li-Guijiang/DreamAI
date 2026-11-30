# Local Setup Guide

<p align="center"><img src="https://cdn.jsdelivr.net/gh/Li-Guijiang/DreamAI@main/assets/brand/banner-docs.webp" alt="Animated Dream AI documentation banner" width="720"></p>

<sub>[Back to the documentation index](./README.md)</sub>

A step-by-step guide to run Dream AI on your own machine. Windows steps are
primary; macOS and Linux notes are included where they differ.

## Prerequisites

- **Python 3.11 or newer** installed. Check in a terminal:

  ```bash
  python --version
  ```

- **Git** installed and logged in to GitHub.

## 1. Get the Code

```bash
git clone https://github.com/Li-Guijiang/DreamAI.git
cd DreamAI
```

## 2. Create a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux:**

```bash
python -m venv .venv
source .venv/bin/activate
```

When activated, your terminal prompt shows `(.venv)`.

## 3. Install the Project

```bash
pip install --upgrade pip
pip install -e .
```

For development (tests, linting, and build tools):

```bash
pip install -e ".[dev]"
```

## 4. Configure the Model

Copy the example environment file:

**Windows:**

```powershell
copy .env.example .env
```

**macOS / Linux:**

```bash
cp .env.example .env
```

Open `.env` and fill in:

- `DREAMAI_API_KEY`: your provider API key.
- `DREAMAI_BASE_URL`: the provider endpoint (defaults to DeepSeek).
- `DREAMAI_MODEL`: the model name.
- `DREAMAI_PROVIDER`: the provider id (default `deepseek`). Used by the CLI
  override helper; the web service has its own provider registry.
- `DREAMAI_SYSTEM_PROMPT`: the assistant persona.

> Leave `DREAMAI_API_KEY` empty to run offline demo mode. The agent still
> starts, but replies come from the local placeholder provider, not a real model.

### Memory settings

- `DREAMAI_PERSISTENCE`: `true` (default) saves the session history and
  preferences to disk and restores them on the next start; `false` keeps
  everything in memory for the current process only.
- `DREAMAI_DATA_DIR`: directory for `session.json` and `preferences.json`.
  Defaults to `~/.dream_ai`. Use a relative path such as `.dream_ai/` for a
  project-scoped data folder.

### Tool settings

- `DREAMAI_TOOLS_ENABLED`: `true` (default) registers the tool registry;
  `false` disables every tool.
- `DREAMAI_FILE_ACCESS_ENABLED`: `false` (default). When `true`, `file_read`
  and `file_write` are registered; paths are confined to the workspace
  directory, and `file_write` asks for confirmation before changing files.
- `DREAMAI_WEB_SEARCH_ENABLED`: `false` (default). When `true`, the instant
  answer web search tool is registered; it needs network access.
- `DREAMAI_WORKSPACE_DIR`: sandbox directory for file tools. Defaults to
  `<data_dir>/workspace`.

Tool inputs are bounded: the calculator accepts at most 500 characters, 200
AST nodes and an exponent of 1000; web search accepts a 300-character query
and a response of at most 2 MiB. Exceeding a limit returns a clear tool error
rather than a truncated result.

### Autonomy settings

- `DREAMAI_AUTONOMY_ENABLED`: `true` (default) enables `/run` autonomous
  tasks; `false` disables the multi-step loop entirely.
- `DREAMAI_MAX_STEPS`: maximum number of tool actions per autonomous run
  (default `10`, capped at `100`). The loop stops when this budget is exhausted.
- `DREAMAI_MAX_RETRIES`: extra retries after a tool failure, per plan step
  (default `2`, capped at `20`; `0` disables retries).

Values above the cap are clamped, and the CLI prints the names of clamped
settings at startup. A typo such as an extra nine no longer turns one run into
an unbounded job.
- `DREAMAI_AUTONOMY_VERBOSE`: `false` (default). When `true`, every
  think/act/observe/reflect event is printed live while a task runs.

### Terminal animation

- `DREAMAI_ANIMATIONS`: `auto` (default) follows the `prefers-reduced-motion`
  setting; `true` and `false` force the switch.
- `DREAMAI_ANIMATION_SPEED`: multiplier for typing and spinner effects
  (default `1.0`, clamped to `0.25`–`4.0`).

## 5. Run Dream AI

```bash
python -m dream_ai
```

Type a message and press Enter. Commands inside the chat:

| Command | Action |
|---|---|
| `/help` | Show available commands |
| `/run <objective>` | Run an autonomous multi-step task through the think → act → observe → reflect loop |
| `/trace` | Review the plan, step status, and trace of the last autonomous task |
| `/tools` | List registered tools, risk level, and arguments |
| `/tool <name> <json>` | Run a tool with JSON arguments |
| `/remember <text>` | Record a preference to long-term memory |
| `/memory` | Show remembered preferences |
| `/forget` | Clear all remembered preferences |
| `/clear` | Clear the current conversation history |
| `/about` | Show provider, tools, autonomy, session info, and remembered preferences |
| `/quit` or `/exit` | Exit |

## 6. Run the Examples

```bash
python examples/basic_chat.py
python examples/tool_demo.py
python examples/autonomy_demo.py
```

`tool_demo.py` lists the registered tools and runs the safe calculator and
clock tools without any API key. `autonomy_demo.py` runs a small autonomous
task through the planner and loop and prints the plan, trace, and summary.

## 7. Run Tests and Lint

```bash
pytest
ruff check dream_ai tests
```

## Common Issues

### `python` is not recognized
Install Python from python.org, enable "Add Python to PATH" during install,
then reopen the terminal.

### `No module named openai`
Make sure the virtual environment is activated, then reinstall dependencies:

```bash
pip install -r requirements.txt
```

### The agent replies with "[Local demo mode]"
No API key was detected. Fill `DREAMAI_API_KEY` in `.env` and restart.

### Provider authentication error
Verify the API key, `DREAMAI_BASE_URL`, and `DREAMAI_MODEL` match the chosen
provider, and that the key has not expired.

### Port or network blocked
Check your proxy or firewall settings if a hosted endpoint cannot be reached.
