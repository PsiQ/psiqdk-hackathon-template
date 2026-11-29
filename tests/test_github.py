"""The `use_github` question: a local-only project carries nothing GitHub-specific."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest
import yaml

from .conftest import RENDER_CASES, render

GITHUB_ONLY_FEATURES = ["github_actions"]


def answers(project: Path) -> dict:
    return yaml.safe_load((project / ".copier-answers.yml").read_text())


def jsonc(path: Path) -> dict:
    """devcontainer.json allows `//` comments, which the json module does not."""
    return json.loads(re.sub(r"^\s*//.*$", "", path.read_text(), flags=re.MULTILINE))


def test_local_defaults_leave_out_github_features(tmp_path: Path) -> None:
    project = render(tmp_path / "project", use_github=False)

    features = answers(project)["features"]
    assert not set(GITHUB_ONLY_FEATURES) & set(features)
    assert "devcontainer" not in features, "a devcontainer is on by default for Codespaces"
    assert {"ruff", "pre-commit", "notebooks"} <= set(features)
    assert not (project / ".github" / "workflows").exists()


def test_local_project_does_not_ask_for_a_github_owner(tmp_path: Path) -> None:
    project = render(tmp_path / "project", use_github=False)
    assert "github_owner" not in answers(project)


@pytest.mark.parametrize("feature", GITHUB_ONLY_FEATURES)
def test_github_only_features_are_refused_without_github(tmp_path: Path, feature: str) -> None:
    with pytest.raises(ValueError, match="needs a GitHub repository"):
        render(tmp_path / "project", use_github=False, features=[feature])


def test_local_project_links_to_no_repository(tmp_path: Path) -> None:
    project = render(tmp_path / "project", **RENDER_CASES["local"])

    assert "urls" not in tomllib.loads((project / "pyproject.toml").read_text())["project"]
    mkdocs = (project / "mkdocs.yml").read_text()
    assert "repo_url" not in mkdocs
    assert "site_url" not in mkdocs
    assert "git clone" not in (project / "docs" / "index.md").read_text()


def test_local_readme_does_not_send_people_to_codespaces(tmp_path: Path) -> None:
    project = render(tmp_path / "project", **RENDER_CASES["local"])
    readme = (project / "README.md").read_text()

    assert "Codespaces" not in readme
    assert "Reopen in Container" in readme
    assert "github-cli" not in json.dumps(jsonc(project / ".devcontainer" / "devcontainer.json"))


def test_blank_github_owner_leaves_links_out(tmp_path: Path) -> None:
    """Someone who has not picked an owner yet gets no links rather than broken ones."""
    project = render(tmp_path / "project", github_owner="", features=["docs"])

    assert "urls" not in tomllib.loads((project / "pyproject.toml").read_text())["project"]
    assert "repo_url" not in (project / "mkdocs.yml").read_text()
    assert "git clone" not in (project / "docs" / "index.md").read_text()


def test_github_owner_builds_every_link(tmp_path: Path) -> None:
    project = render(tmp_path / "project", github_owner="example-org", features=["docs"])
    url = "https://github.com/example-org/test-project"

    assert tomllib.loads((project / "pyproject.toml").read_text())["project"]["urls"]["Repository"] == url
    assert yaml.safe_load((project / "mkdocs.yml").read_text())["repo_url"] == url
    assert f"git clone {url}.git" in (project / "docs" / "index.md").read_text()


def test_no_link_has_an_empty_owner(rendered_case: Path) -> None:
    """`github.com//` is what a template that forgot to check for a blank owner writes."""
    for path in rendered_case.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert "github.com//" not in text, f"empty GitHub owner in {path}"
            assert "://.github.io" not in text, f"empty GitHub owner in {path}"
