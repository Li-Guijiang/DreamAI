"""CI must install every dependency that a test guards with importorskip.

``importorskip`` is the right way to keep a test file importable without an
optional extra, but when CI does not install that extra the same tests are
skipped on every run and the job still reports success. This check reads the
declared requirements (following ``-r`` includes) and fails locally if a skipped
module was never declared.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# import name -> distribution name, when the two differ
DISTRIBUTION = {
    "yaml": "PyYAML",
    "PIL": "Pillow",
    "dotenv": "python-dotenv",
}


def declared_distributions(extra: str | None = None) -> set[str]:
    """Declared packages from requirements-dev, or from a pyproject extra.

    Both install paths must cover the web tests: CI uses the requirements file,
    while an editable install uses the ``dev`` extra.
    """
    if extra is not None:
        import tomllib

        data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        values = data.get("project", {}).get("optional-dependencies", {}).get(extra, [])
        return {
            re.match(r"^([A-Za-z0-9_.-]+)", item).group(1).lower().replace("_", "-")
            for item in values
            if re.match(r"^([A-Za-z0-9_.-]+)", item)
        }

    seen: set[Path] = set()

    def collect(path: Path) -> set[str]:
        path = path.resolve()
        if path in seen or not path.is_file():
            return set()
        seen.add(path)
        names: set[str] = set()
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("-r "):
                names |= collect(path.parent / line[3:].strip())
                continue
            match = re.match(r"^([A-Za-z0-9_.-]+)", line)
            if match:
                names.add(match.group(1).lower().replace("_", "-"))
        return names

    return collect(ROOT / "requirements-dev.txt")


def skipped_modules() -> set[str]:
    modules: set[str] = set()
    pattern = re.compile(r"importorskip\(\s*[\"']([A-Za-z0-9_.-]+)")
    for path in (ROOT / "tests").glob("test_*.py"):
        modules.update(pattern.findall(path.read_text(encoding="utf-8")))
    return modules


def test_every_skipped_module_is_a_declared_dependency() -> None:
    declared = declared_distributions()
    skipped = skipped_modules()

    assert skipped, "no importorskip guards found; this check needs updating"
    missing = []
    for module in sorted(skipped):
        distribution = DISTRIBUTION.get(module, module)
        if distribution.lower() not in declared:
            missing.append(f"{module} (declare {distribution})")
    assert not missing, f"CI would skip these tests: {', '.join(missing)}"


def test_requirements_dev_includes_the_web_suite() -> None:
    # A single missing -r line hid dozens of web assertions from CI.
    text = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")

    assert "web/requirements.txt" in text
    assert "fastapi" in declared_distributions()


def test_the_editable_dev_extra_agrees_with_ci() -> None:
    # ``pip install -e .[dev]`` must skip no test that CI runs.
    ci = declared_distributions()
    extra = declared_distributions("dev")

    assert "fastapi" in extra
    assert "httpx" in extra
    assert "pytest" in extra and "pytest" in ci
