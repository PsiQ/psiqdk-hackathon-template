"""The generated project is a working Python project, not just well-formed text.

These tests install PsiQDK from PyPI and run the generated test suite, so they are
slow and need network access. They are skipped unless RUN_INTEGRATION=1, and CI sets
that. This is the test that catches PsiQDK changing an API out from under the
example, so do not let it rot.
"""

from __future__ import annotations

import os
import subprocess
import tomllib
from pathlib import Path

import pytest

from .conftest import render

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_INTEGRATION") != "1",
    reason="set RUN_INTEGRATION=1 to install PsiQDK and run the generated project",
)


def uv(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["uv", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=900,
    )
    if result.returncode != 0:
        pytest.fail(f"`uv {' '.join(args)}` failed:\n{result.stdout}\n{result.stderr}")
    return result


@pytest.fixture(scope="module")
def installed_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A rendered project with its dependencies installed. Built once, reused."""
    project = render(tmp_path_factory.mktemp("integration") / "project")
    uv("sync", cwd=project)
    return project


def test_generated_tests_pass(installed_project: Path) -> None:
    """The example qubricks work against the real PsiQDK on PyPI."""
    result = uv("run", "pytest", "-q", cwd=installed_project)
    assert "passed" in result.stdout


def test_package_is_importable_and_versioned(installed_project: Path) -> None:
    result = uv(
        "run",
        "python",
        "-c",
        "import test_project; print(test_project.__version__)",
        cwd=installed_project,
    )
    assert result.stdout.strip() == "0.1.0"


def test_psiqdk_floor_matches_copier_default(installed_project: Path) -> None:
    """The pin in copier.yml is what actually lands in the project."""
    data = tomllib.loads((installed_project / "pyproject.toml").read_text())
    assert any(dep.startswith("psiqdk>=") for dep in data["project"]["dependencies"])


@pytest.fixture(scope="module")
def checked_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A project with every check enabled, installed. Built once, reused."""
    project = render(
        tmp_path_factory.mktemp("checks") / "project",
        features=["ruff", "pre-commit", "pyright", "notebooks", "docs"],
    )
    uv("sync", cwd=project)
    return project


def test_generated_code_passes_its_own_lint(checked_project: Path) -> None:
    """Shipping code that fails the linter we configured is an own goal."""
    uv("run", "ruff", "check", ".", cwd=checked_project)
    uv("run", "ruff", "format", "--check", ".", cwd=checked_project)


def test_generated_code_passes_its_own_type_check(checked_project: Path) -> None:
    uv("run", "pyright", cwd=checked_project)


def test_precommit_passes_on_a_fresh_project(tmp_path: Path) -> None:
    """The README's `uv run pre-commit run --all-files` passes before anyone edits a file.

    A hook that fixes a file also fails the run, so this catches a template file
    that some hook would rewrite. Every feature is on, and the licence is BSD-3-Clause,
    whose published text ends its first line with a space.
    """
    project = render(
        tmp_path / "project",
        features=["ruff", "pre-commit", "pyright", "github_actions", "notebooks", "docs", "devcontainer"],
        license="BSD-3-Clause",
    )
    subprocess.run(["git", "init"], cwd=project, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True, capture_output=True)
    uv("run", "pre-commit", "run", "--all-files", "--show-diff-on-failure", cwd=project)


def test_checks_leave_existing_code_in_background_alone(tmp_path: Path) -> None:
    """Code a team brings is reference material: no hook or lint may rewrite or fail on it."""
    project = render(tmp_path / "project", features=["ruff", "pre-commit", "pyright"])
    existing = project / "background" / "code" / "circuit.py"
    messy = "import os, sys   \nfrom qiskit import QuantumCircuit\nqc=QuantumCircuit( 2 )\nqc.h(0)"
    existing.write_text(messy)
    subprocess.run(["git", "init"], cwd=project, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True, capture_output=True)

    uv("run", "pre-commit", "run", "--all-files", "--show-diff-on-failure", cwd=project)
    uv("run", "ruff", "check", ".", cwd=project)
    uv("run", "ruff", "format", "--check", ".", cwd=project)
    uv("run", "pyright", cwd=project)
    assert existing.read_text() == messy


def test_docs_site_builds_strictly(checked_project: Path) -> None:
    """--strict means a broken link or an unresolvable docstring fails the build."""
    uv("run", "mkdocs", "build", "--strict", cwd=checked_project)


def test_notebook_runs_top_to_bottom(checked_project: Path) -> None:
    """A quickstart whose cells error is worse than no quickstart.

    ``--with nbclient`` supplies the executor here rather than adding it to the
    template: participants run the notebook in an editor, not from a terminal.
    """
    uv(
        "run",
        "--with",
        "nbclient",
        "jupyter",
        "execute",
        "notebooks/quickstart.ipynb",
        cwd=checked_project,
    )


def test_example_has_no_deprecation_warnings(installed_project: Path) -> None:
    """Shipping code that warns on import teaches participants the wrong idioms."""
    uv(
        "run",
        "python",
        "-W",
        "error::FutureWarning",
        "-W",
        "error::DeprecationWarning",
        "-c",
        (
            "from psiqdk.workbench import QPU, Qubits\n"
            "from test_project.qubricks import PhaseFlipAllOnes\n"
            "qc = QPU(num_qubits=5)\n"
            "index = Qubits(3, 'index', qc)\n"
            "PhaseFlipAllOnes().compute(index)\n"
        ),
        cwd=installed_project,
    )
