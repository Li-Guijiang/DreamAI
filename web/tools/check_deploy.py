"""Check that the deployment configuration keeps its security and cache invariants.

The nginx site file is copied to a server, not imported by the app, so nothing in
the test suite notices when a security header is dropped or a cache directive is
"simplified". Each invariant below failed at least once in practice:

* a missing ``add_header`` removes the protection from every response;
* ``unsafe-inline`` in the CSP silently allows the exact scripts the policy exists
  to block;
* an ``expires`` on HTML pages keeps users on an old build after a release.

Read-only. Exits non-zero when an invariant is missing.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

REQUIRED_HEADERS = (
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
    "Strict-Transport-Security",
    "Content-Security-Policy",
)


def check(root: Path = ROOT) -> dict:
    deploy = root / "web" / "deploy"
    conf = deploy / "nginx.conf"
    service = deploy / "dreamai-web.service"
    install = deploy / "install.sh"
    problems: list[str] = []

    if not conf.is_file():
        return {"ok": False, "problems": ["web/deploy/nginx.conf is missing"]}

    text = conf.read_text(encoding="utf-8")
    for header in REQUIRED_HEADERS:
        if f"add_header {header}" not in text:
            problems.append(f"nginx.conf: missing {header}")
    if re.search(r"unsafe-inline|unsafe-eval", text):
        problems.append("nginx.conf: the CSP allows unsafe-inline or unsafe-eval")

    if not re.search(r"^\s*gzip on;", text, re.M):
        problems.append("nginx.conf: gzip is off")
    if "gzip_types" not in text:
        problems.append("nginx.conf: gzip_types is missing")

    assets = re.search(r"location /assets/\s*\{(.*?)\}", text, re.S)
    if not assets:
        problems.append("nginx.conf: no /assets/ location")
    elif not re.search(r"expires\s+1y;", assets.group(1)):
        problems.append("nginx.conf: versioned assets are not cached for a year")

    if not re.search(r"location\s+~\*\s+\\\.html\$\s*\{", text):
        problems.append("nginx.conf: HTML pages have no cache rule")
    if not re.search(r"location = /index\.html\s*\{\s*expires -1;", text, re.S):
        problems.append("nginx.conf: index.html is cacheable")

    if not service.is_file():
        problems.append("dreamai-web.service is missing")
    else:
        unit = service.read_text(encoding="utf-8")
        for key in ("Restart=", "ExecStart=", "User=", "NoNewPrivileges="):
            if key not in unit:
                problems.append(f"dreamai-web.service: missing {key.rstrip('=')}")

    if not install.is_file():
        problems.append("install.sh is missing")

    return {
        "ok": not problems,
        "problems": problems,
        "headers": len(REQUIRED_HEADERS),
        "port": bool(re.search(r"127\.0\.0\.1:__PORT__", text)),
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
        print(f"deploy: {result.get('headers', 0)} security headers checked")
        for problem in result["problems"]:
            print(f"  DEPLOY INVARIANT: {problem}")
        print("deploy: OK" if result["ok"] else "deploy: FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
