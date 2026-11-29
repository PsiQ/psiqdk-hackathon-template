"""This repository is public, and so are many generated projects, so nothing internal may appear."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .conftest import TEMPLATE_ROOT

PUBLIC_HOSTS = {"docs.construct.psiquantum.com"}
COMPANY_HOST = re.compile(r"\b(?:[a-z0-9-]+\.)*psiquantum\.com\b", re.IGNORECASE)


def internal_hosts(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return {host.lower() for host in COMPANY_HOST.findall(text)} - PUBLIC_HOSTS


def test_generated_projects_name_no_internal_host(rendered_case: Path) -> None:
    """Participants push their projects to their own repositories, often public ones."""
    for path in rendered_case.rglob("*"):
        if path.is_file():
            assert not internal_hosts(path), f"{path.relative_to(rendered_case)}: {internal_hosts(path)}"


def test_this_repository_names_no_internal_host() -> None:
    """Every file here is published: tests, CI and the raw template included."""
    publishable = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=TEMPLATE_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert "README.md" in publishable

    for name in publishable:
        path = TEMPLATE_ROOT / name
        if path.is_file():
            assert not internal_hosts(path), f"{name}: {internal_hosts(path)}"
