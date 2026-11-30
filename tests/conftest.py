"""Shared helpers for rendering the template under test.

Every test renders the template from the working copy, so a test run reflects
uncommitted changes rather than the last commit.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

import pytest
from copier import run_copy

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent

# The render matrix. Each entry is a set of answers that CI renders end to end.
# Adding a question or a feature means adding it to the relevant case here.
RENDER_CASES: dict[str, dict] = {
    "defaults": {},
    "custom": {
        "project_name": "Magic State Cultivation Study",
        "project_slug": "magic-state-cultivation",
        "package_name": "magic_state_cultivation",
        "description": "Resource estimates for cultivating magic states.",
        "author_name": "Ada Lovelace",
        "author_email": "ada@example.com",
        "github_owner": "example-org",
        "python_version": "3.13",
    },
    "minimal": {
        "agent_tools": [],
        "features": [],
    },
    "local": {
        "use_github": False,
        "features": [
            "ruff",
            "pre-commit",
            "pyright",
            "notebooks",
            "docs",
            "devcontainer",
        ],
    },
    "everything": {
        "agent_tools": ["cursor", "claude", "codex", "copilot", "gemini"],
        "features": [
            "ruff",
            "pre-commit",
            "pyright",
            "github_actions",
            "notebooks",
            "docs",
            "devcontainer",
        ],
        "license": "Apache-2.0",
    },
}

# Each optional feature, and the files selecting it should produce.
FEATURE_FILES: dict[str, list[str]] = {
    "ruff": [],  # configured inside pyproject.toml
    "pre-commit": [".pre-commit-config.yaml"],
    "pyright": [],  # configured inside pyproject.toml
    "github_actions": [".github/workflows/ci.yml"],
    "notebooks": ["notebooks/quickstart.ipynb"],
    "devcontainer": [".devcontainer/devcontainer.json", ".devcontainer/setup.sh"],
    "docs": [
        "mkdocs.yml",
        "docs/index.md",
        "docs/plan.md",
        "docs/progress.md",
        "docs/results.md",
        "docs/reference.md",
    ],
}

# Each agent tool, and the files selecting it should produce.
AGENT_TOOL_FILES: dict[str, list[str]] = {
    "claude": ["CLAUDE.md", ".claude/settings.json"],
    "cursor": [".cursor/rules/psiqdk.mdc"],
    "copilot": [".github/copilot-instructions.md"],
    "gemini": [".gemini/settings.json"],
    "codex": [],  # reads AGENTS.md natively, so there is nothing to write
}


# Answers to the questions with no default, which every render has to supply.
REQUIRED_ANSWERS: dict[str, str] = {
    "project_name": "Test Project",
    "author_name": "Test Author",
    "author_email": "test@example.com",
}


# A render costs over a second, nearly all of it in the git subprocesses Copier
# spawns, and the suite asks for the same answers many times over. So each set of
# answers is rendered once per test process and copied out to every caller, who
# can then modify their copy freely.
_RENDER_CACHE = tempfile.TemporaryDirectory(prefix="template-renders-")
_RENDERED: dict[str, Path] = {}


def render(dst: Path, **answers) -> Path:
    """Render the template into `dst` with `answers`, taking defaults for the rest."""
    data = {**REQUIRED_ANSWERS, **answers}
    key = json.dumps(data, sort_keys=True)
    if key not in _RENDERED:
        cached = Path(tempfile.mkdtemp(dir=_RENDER_CACHE.name)) / "project"
        run_copy(
            str(TEMPLATE_ROOT),
            str(cached),
            data=data,
            # Without this Copier renders the newest tag and ignores the working copy.
            vcs_ref="HEAD",
            defaults=True,
            quiet=True,
            unsafe=False,
        )
        _RENDERED[key] = cached
    shutil.copytree(_RENDERED[key], dst, symlinks=True, dirs_exist_ok=True)
    return dst


@pytest.fixture
def rendered(tmp_path: Path) -> Path:
    """A project rendered with default answers."""
    return render(tmp_path / "project")


@pytest.fixture(params=sorted(RENDER_CASES), ids=sorted(RENDER_CASES))
def rendered_case(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    """A project rendered for each entry in the render matrix."""
    return render(tmp_path / "project", **RENDER_CASES[request.param])
