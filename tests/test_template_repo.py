"""Facts about the template repository itself that live in two places and must agree."""

from __future__ import annotations

import re
import tomllib

import yaml

from .conftest import TEMPLATE_ROOT

COPIER = yaml.safe_load((TEMPLATE_ROOT / "copier.yml").read_text())
PYPROJECT = tomllib.loads((TEMPLATE_ROOT / "pyproject.toml").read_text())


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


def test_version_is_the_newest_changelog_release() -> None:
    changelog = (TEMPLATE_ROOT / "CHANGELOG.md").read_text()
    releases = re.findall(r"^## (\d+\.\d+\.\d+) - ", changelog, flags=re.MULTILINE)
    assert PYPROJECT["project"]["version"] == releases[0]


def test_min_copier_version_is_the_one_the_tests_run_on() -> None:
    """An older Copier is then refused up front, not halfway through the questions."""
    copier = next(dep for dep in PYPROJECT["dependency-groups"]["dev"] if dep.startswith("copier"))
    assert copier == f"copier>={COPIER['_min_copier_version']}"
