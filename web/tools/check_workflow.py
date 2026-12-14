"""Check that the engineering workflow adopted from mature projects stays on.

Configuration that is not executed decays silently. A contributor can remove
`strict = true` from pytest, drop a Ruff rule family or delete the pre-commit
file, and every test in the suite still passes. This guard turns those choices
into explicit, reviewable failures.

Read-only. Exits non-zero when a workflow invariant is missing.
"""

from __future__ import annotations

import argparse
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

REQUIRED_RUFF_RULES = (
    "E",
    "F",
    "I",
    "UP",
    "B",
    "C4",
    "PTH",
    "T10",
    "PIE",
    "RET",
    "YTT",
    "RUF",
    "SIM",
    "PLW1510",
)


def check(root: Path = ROOT) -> dict:
    pyproject = root / "pyproject.toml"
    workflow = root / ".github" / "workflows" / "ci.yml"
    problems: list[str] = []

    if not pyproject.is_file():
        return {"ok": False, "problems": ["pyproject.toml is missing"], "rules": 0}

    config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    pytest = config.get("tool", {}).get("pytest", {}).get("ini_options", {})
    if pytest.get("strict") is not True:
        problems.append("pytest strict marker handling is disabled")

    selected = config.get("tool", {}).get("ruff", {}).get("lint", {}).get("select", [])
    missing_rules = [rule for rule in REQUIRED_RUFF_RULES if rule not in selected]
    problems.extend(f"Ruff rule {rule} is no longer enabled" for rule in missing_rules)

    for required in (".github/dependabot.yml", ".pre-commit-config.yaml", "SECURITY.md"):
        if not (root / required).is_file():
            problems.append(f"{required} is missing")

    precommit = root / ".pre-commit-config.yaml"
    if precommit.is_file() and "ruff-pre-commit" not in precommit.read_text(encoding="utf-8"):
        problems.append("pre-commit does not run Ruff")

    if workflow.is_file():
        content = workflow.read_text(encoding="utf-8")
        if "web/tools/bench.py" not in content:
            problems.append("CI does not run the hot-path benchmark")
        invocations = re.findall(r"python web/tools/(check_[a-z_]+\.py)", content)
        repeats = sorted({name for name in invocations if invocations.count(name) > 1})
        problems.extend(f"{name} is invoked more than once in CI" for name in repeats)

    return {
        "ok": not problems,
        "problems": problems,
        "rules": len(REQUIRED_RUFF_RULES),
        "strict": pytest.get("strict") is True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = check(args.root)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"workflow: {result['rules']} Ruff rules, strict={result['strict']}")
        for problem in result["problems"]:
            print(f"  WORKFLOW DRIFT: {problem}")
        print("workflow: OK" if result["ok"] else "workflow: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
