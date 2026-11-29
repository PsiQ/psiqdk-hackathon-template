"""Facts about the template repository itself that live in two places and must agree."""

from __future__ import annotations

import yaml

from .conftest import TEMPLATE_ROOT

COPIER = yaml.safe_load((TEMPLATE_ROOT / "copier.yml").read_text())


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def workflow(name: str) -> dict:
    return yaml.safe_load((TEMPLATE_ROOT / ".github/workflows" / name).read_text())


def test_nightly_runs_the_default_python_and_the_newest_choice() -> None:
    """Most participants keep the default, and every generated project's CI adds the newest."""
    python = COPIER["python_version"]
    newest = max(python["choices"], key=version_key)
    job = workflow("template-nightly.yml")["jobs"]["latest-psiqdk"]

    assert job["strategy"]["matrix"]["python-version"] == [python["default"], newest]
    assert job["strategy"]["fail-fast"] is False, "a break on one Python must not hide the other"
    setup_uv = next(step for step in job["steps"] if step.get("uses", "").startswith("astral-sh/setup-uv"))
    assert setup_uv["with"]["python-version"] == "${{ matrix.python-version }}"
