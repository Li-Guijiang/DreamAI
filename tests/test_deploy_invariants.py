"""Deployment invariants: a dropped header or cache rule must fail the check."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "tools"))

import check_deploy  # noqa: E402

CONF = """server {
    gzip on;
    gzip_types text/css application/javascript;
    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;
    add_header Permissions-Policy "camera=()" always;
    add_header Strict-Transport-Security "max-age=15552000" always;
    add_header Content-Security-Policy "default-src 'self'" always;
    location /assets/ {
        expires 1y;
        try_files $uri =404;
    }
    location = /index.html { expires -1; }
    location ~* \\.html$ {
        expires -1;
    }
    location / { try_files $uri /index.html; }
    proxy_pass http://127.0.0.1:__PORT__;
}
"""

UNIT = """[Service]
User=dream
ExecStart=/bin/true
Restart=always
NoNewPrivileges=true
"""


def make_tree(root: Path) -> Path:
    deploy = root / "web" / "deploy"
    deploy.mkdir(parents=True)
    (deploy / "nginx.conf").write_text(CONF, encoding="utf-8")
    (deploy / "dreamai-web.service").write_text(UNIT, encoding="utf-8")
    (deploy / "install.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    return root


def test_the_complete_configuration_passes(tmp_path: Path) -> None:
    assert check_deploy.check(make_tree(tmp_path))["ok"] is True


def test_a_dropped_security_header_is_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    conf = root / "web" / "deploy" / "nginx.conf"
    conf.write_text(CONF.replace("add_header X-Frame-Options DENY always;\n", ""), encoding="utf-8")

    result = check_deploy.check(root)

    assert result["ok"] is False
    assert any("X-Frame-Options" in p for p in result["problems"])


def test_an_unsafe_csp_is_rejected(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    conf = root / "web" / "deploy" / "nginx.conf"
    conf.write_text(
        CONF.replace("default-src 'self'", "default-src 'self' 'unsafe-inline'"), encoding="utf-8"
    )

    result = check_deploy.check(root)

    assert any("unsafe-inline" in p for p in result["problems"])


def test_a_short_asset_cache_is_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    conf = root / "web" / "deploy" / "nginx.conf"
    conf.write_text(CONF.replace("expires 1y;", "expires 7d;"), encoding="utf-8")

    result = check_deploy.check(root)

    assert any("year" in p for p in result["problems"])


def test_a_service_unit_without_hardening_is_reported(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    unit = root / "web" / "deploy" / "dreamai-web.service"
    unit.write_text(UNIT.replace("NoNewPrivileges=true\n", ""), encoding="utf-8")

    result = check_deploy.check(root)

    assert any("NoNewPrivileges" in p for p in result["problems"])


def test_the_published_deployment_passes() -> None:
    root = Path(__file__).resolve().parent.parent

    result = check_deploy.check(root)

    assert result["ok"] is True, result["problems"]
