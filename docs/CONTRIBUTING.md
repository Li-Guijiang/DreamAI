# Contributing to Dream AI

<p align="center"><img src="https://cdn.jsdelivr.net/gh/Li-Guijiang/DreamAI@main/assets/brand/banner-docs.webp" alt="Animated Dream AI documentation banner" width="720"></p>

<sub>[Back to the documentation index](./README.md)</sub>

Thank you for helping build Dream AI. Contributions of all kinds are welcome:
code, documentation, bug reports, ideas, and feedback.

## 提交前检查

安装并启用标准检查钩子：

```bash
python -m pip install pre-commit
pre-commit install
pre-commit run --all-files
```

钩子覆盖尾部空白、文件末尾换行、YAML 与 TOML 语法、大文件拦截、
Ruff 检查与格式化，以及"每个交付守卫在 CI 中恰好调用一次"。
完整守卫套件仍只在 CI 运行，因为它需要可用的虚拟环境和站点资源。

## 安全问题

请勿通过公开 issue 报告安全缺陷。披露范围、响应时限与已实施的加固措施见仓库根目录的
`SECURITY.md`。依赖更新由 `.github/dependabot.yml` 每周一自动提出，
Python 测试工具链与 Web 框架分别分组，便于审阅。

## Getting Started

1. Fork the repository and clone your fork.
2. Create a virtual environment and install dev dependencies:

   ```bash
   python -m venv .venv
   # Windows:        .venv\Scripts\activate
   # macOS / Linux:  source .venv/bin/activate
   pip install -r requirements-dev.txt
   ```

3. Copy `.env.example` to `.env` for local testing (leave the API key empty to
   use offline demo mode).

## Development Workflow

- Create a short, descriptive branch from `main`, e.g. `feat/persistent-memory`.
- Keep changes focused: one feature or fix per pull request.
- Add or update tests for behavior you change.
- Run the checks before opening a PR:

  ```bash
  pytest
  ruff check dream_ai tests examples web/app web/tools
  ruff format --check dream_ai tests examples web/app web/tools
  node desktop/test/ci.js
  python web/tools/make_downloads.py --check
  for tool in check_assets check_site check_env_docs check_docs_index \
              check_meta check_versions check_dom_refs check_sitemap check_copy \
              check_css check_classes check_deploy check_contrast check_budget; do
    python web/tools/$tool.py || exit 1
  done
  node --check web/web/assets/js/app.js
  ```

  That list is the same set CI runs. Running only the two or three checks a
  change seems to touch is the usual reason a green local branch fails in CI.

  `web/tools/archive/` is excluded from lint and format checks: those are
  one-off operational scripts kept for traceability (see `web/tools/README.md`).

## Commit Message Style

Use short imperative messages, prefixed by a type:

- `feat: add persistent session memory`
- `fix: handle empty API key gracefully`
- `docs: update roadmap for v0.2`
- `test: cover tool registry lookup errors`
- `refactor: split provider factory from CLI`

## Code Style

- Python 3.11+ type hints.
- Follow the existing module layout under `dream_ai/`.
- Keep the agent core free of provider-specific details.
- Public interfaces should be documented with a short docstring.

## Pull Request Checklist

- [ ] `pytest` passes locally.
- [ ] `ruff check` reports no errors on the paths CI checks.
- [ ] `ruff format --check dream_ai tests examples web/app web/tools` reports no changes.
- [ ] New behavior has tests.
- [ ] Documentation is updated for user-facing changes.
- [ ] No secrets, API keys, or personal data are committed.

## Reporting Issues

- Use the issue templates when available.
- Include steps to reproduce, expected behavior, and actual behavior.
- Attach logs or screenshots where helpful.

## Code of Conduct

By participating, you agree to uphold our [Code of Conduct](./CODE_OF_CONDUCT.md).
