"""The generated project's default test run skips slow tests, and CI runs them.

Agents run the default suite before every commit, so it has to stay quick; a test
too slow for that is marked slow instead of deleted. These tests run the generated
pytest configuration against stand-in tests rather than the example ones, which
need PsiQDK installed.
"""

from __future__ import annotations

import shlex
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml

from .conftest import render

MARKED_TESTS = """\
import pytest


def test_fast():
    pass


@pytest.mark.slow
def test_slow():
    pass
"""


def project_with_tests(dst: Path, tests: str, **answers) -> Path:
    project = render(dst, **answers)
    (project / "tests" / "test_example.py").unlink()
    (project / "tests" / "test_marks.py").write_text(tests)
    return project


def run_pytest(command: str, project: Path) -> subprocess.CompletedProcess[str]:
    """Run a documented `uv run pytest ...` command with this environment's pytest."""
    args = shlex.split(command)
    assert args[:3] == ["uv", "run", "pytest"], f"not a pytest command: {command}"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args[3:]],
        cwd=project,
        capture_output=True,
        text=True,
    )


def test_default_run_skips_slow_tests_and_m_slow_selects_them(tmp_path: Path) -> None:
    project = project_with_tests(tmp_path / "project", MARKED_TESTS)

    default = run_pytest("uv run pytest", project)
    assert default.returncode == 0, default.stdout
    assert "1 passed, 1 deselected" in default.stdout

    slow = run_pytest("uv run pytest -m slow", project)
    assert "1 passed, 1 deselected" in slow.stdout
    assert "2 passed" in run_pytest('uv run pytest -m ""', project).stdout


def test_a_misspelt_slow_mark_fails_rather_than_joining_the_default_run(tmp_path: Path) -> None:
    project = project_with_tests(
        tmp_path / "project", "import pytest\n\n\n@pytest.mark.slwo\ndef test_slow():\n    pass\n"
    )

    result = run_pytest("uv run pytest", project)
    assert result.returncode != 0
    assert "'slwo' not found in `markers`" in result.stdout


def test_ci_runs_the_slow_tests(tmp_path: Path) -> None:
    project = project_with_tests(tmp_path / "project", MARKED_TESTS, features=["github_actions"])
    workflow = yaml.safe_load((project / ".github/workflows/ci.yml").read_text())
    [command] = [step["run"] for step in workflow["jobs"]["test"]["steps"] if "pytest" in step.get("run", "")]

    result = run_pytest(command, project)
    assert result.returncode == 0, result.stdout
    assert "test_slow PASSED" in result.stdout


def test_agents_md_says_how_to_keep_the_default_suite_fast(rendered: Path) -> None:
    """The threshold agents are told about is the one the durations report uses."""
    agents = (rendered / "AGENTS.md").read_text()
    addopts = tomllib.loads((rendered / "pyproject.toml").read_text())["tool"]["pytest"]["ini_options"]["addopts"]

    assert "`@pytest.mark.slow`" in agents
    assert "uv run pytest -m slow" in agents
    assert "--durations-min=2" in addopts
    assert "2 seconds or more" in agents


def test_agents_md_asks_before_a_long_simulation_or_estimate(rendered: Path) -> None:
    """Statevector runs and resource estimates outside tests cost time too."""
    agents = " ".join((rendered / "AGENTS.md").read_text().split())
    assert "### Expensive runs" in agents
    assert "wait for their go-ahead" in agents
    assert "never what it reports" in agents, "timing a smaller run must not become extrapolating costs"


def test_agents_md_keeps_notebook_runs_short_only_when_there_are_notebooks(tmp_path: Path) -> None:
    advice = "Keep notebook instances small"
    with_notebooks = render(tmp_path / "with", features=["notebooks"])
    without = render(tmp_path / "without", features=[])

    assert advice in (with_notebooks / "AGENTS.md").read_text()
    assert advice not in (without / "AGENTS.md").read_text()
