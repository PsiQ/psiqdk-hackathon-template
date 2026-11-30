"""The opt-in features: each one appears only when asked for."""

from __future__ import annotations

import ast
import json
import os
import tomllib
from pathlib import Path

import pytest
import yaml

from .conftest import FEATURE_FILES, render

ALL_FEATURES = sorted(FEATURE_FILES)


def dev_dependencies(project: Path) -> list[str]:
    data = tomllib.loads((project / "pyproject.toml").read_text())
    return data["dependency-groups"]["dev"]


@pytest.mark.parametrize("feature", ALL_FEATURES)
def test_selecting_a_feature_writes_only_its_files(tmp_path: Path, feature: str) -> None:
    project = render(tmp_path / "project", features=[feature])

    for path in FEATURE_FILES[feature]:
        assert (project / path).is_file(), f"{feature} should have written {path}"

    others = {p for f, paths in FEATURE_FILES.items() if f != feature for p in paths}
    for path in others - set(FEATURE_FILES[feature]):
        assert not (project / path).exists(), f"{path} written without selecting its feature"


def test_no_features_still_gives_a_working_project(tmp_path: Path) -> None:
    """Everything here is optional; the baseline must stand on its own."""
    project = render(tmp_path / "project", features=[])

    assert (project / "pyproject.toml").is_file()
    assert (project / "tests" / "test_example.py").is_file()

    data = tomllib.loads((project / "pyproject.toml").read_text())
    assert "ruff" not in data.get("tool", {})
    assert "pyright" not in data.get("tool", {})
    assert dev_dependencies(project) == ["pytest>=8", "numpy>=1.26"]


@pytest.mark.parametrize(
    "feature,package",
    [
        ("ruff", "ruff"),
        ("pre-commit", "pre-commit"),
        ("pyright", "pyright"),
        ("notebooks", "ipykernel"),
        ("docs", "mkdocs-material"),
    ],
)
def test_feature_adds_its_dev_dependency(tmp_path: Path, feature: str, package: str) -> None:
    project = render(tmp_path / "project", features=[feature])
    assert any(dep.startswith(package) for dep in dev_dependencies(project))


def test_ruff_is_configured_for_the_chosen_python(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["ruff"], python_version="3.11")

    ruff = tomllib.loads((project / "pyproject.toml").read_text())["tool"]["ruff"]
    assert ruff["target-version"] == "py311"
    assert "I" in ruff["lint"]["select"], "import sorting is the rule people most want"


def test_pyright_stays_in_basic_mode(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["pyright"])

    pyright = tomllib.loads((project / "pyproject.toml").read_text())["tool"]["pyright"]
    assert pyright["typeCheckingMode"] == "basic"


def test_precommit_config_is_valid_yaml_with_a_large_file_guard(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["pre-commit"])

    config = yaml.safe_load((project / ".pre-commit-config.yaml").read_text())
    hook_ids = {h["id"] for repo in config["repos"] for h in repo["hooks"]}
    assert "check-added-large-files" in hook_ids
    assert "codespell" in hook_ids


def test_precommit_includes_ruff_only_when_ruff_is_selected(tmp_path: Path) -> None:
    with_ruff = render(tmp_path / "with", features=["pre-commit", "ruff"])
    without = render(tmp_path / "without", features=["pre-commit"])

    assert "ruff-pre-commit" in (with_ruff / ".pre-commit-config.yaml").read_text()
    assert "ruff" not in (without / ".pre-commit-config.yaml").read_text()


def test_precommit_runs_the_same_ruff_as_the_project(tmp_path: Path) -> None:
    """Ruff versions disagree about formatting, so the hook and `uv run ruff` would fight."""
    project = render(tmp_path / "project", features=["pre-commit", "ruff"])

    config = yaml.safe_load((project / ".pre-commit-config.yaml").read_text())
    rev = next(repo["rev"] for repo in config["repos"] if repo["repo"].endswith("/ruff-pre-commit"))
    assert f"ruff=={rev.removeprefix('v')}" in dev_dependencies(project)


def checks_section(readme: str) -> str:
    """The "Checks" section alone, so prose elsewhere cannot fool the test."""
    _, _, after = readme.partition("## Checks")
    return after.split("\n## ")[0]


def test_readme_documents_only_the_selected_features(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["ruff"])
    section = checks_section((project / "README.md").read_text())
    assert "uv run ruff check ." in section
    assert "pyright" not in section

    bare = (render(tmp_path / "bare", features=[]) / "README.md").read_text()
    assert "## Checks" not in bare


def setup_section(readme: str) -> str:
    _, _, after = readme.partition("## Get set up")
    return after.split("\n## ")[0]


def test_setup_installs_the_precommit_hook_only_when_selected(tmp_path: Path) -> None:
    """A hook that is only mentioned under "Checks" never gets installed.

    People follow the setup commands and stop there, so the install belongs in
    the same block as `uv sync`.
    """
    with_hooks = render(tmp_path / "with", features=["pre-commit"])
    without = render(tmp_path / "without", features=[])

    with_setup = setup_section((with_hooks / "README.md").read_text())
    assert "uv sync\nuv run pre-commit install\nuv run pytest\n" in with_setup
    assert "pre-commit" not in setup_section((without / "README.md").read_text())


def test_ci_workflow_is_valid_yaml_with_minimal_permissions(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["github_actions"])

    workflow = yaml.safe_load((project / ".github/workflows/ci.yml").read_text())
    assert workflow["permissions"] == {"contents": "read"}
    assert "test" in workflow["jobs"]


def test_ci_keeps_github_expression_syntax(tmp_path: Path) -> None:
    """`${{ ... }}` is GitHub's syntax; Jinja must pass it through untouched."""
    project = render(tmp_path / "project", features=["github_actions"])

    text = (project / ".github/workflows/ci.yml").read_text()
    assert "${{ matrix.python-version }}" in text
    assert "${{ github.workflow }}" in text


def test_ci_matrix_covers_the_chosen_python_and_the_newest(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["github_actions"], python_version="3.11")

    workflow = yaml.safe_load((project / ".github/workflows/ci.yml").read_text())
    assert workflow["jobs"]["test"]["strategy"]["matrix"]["python-version"] == ["3.11", "3.14"]


def test_ci_matrix_has_no_duplicate_when_newest_is_chosen(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["github_actions"], python_version="3.14")

    workflow = yaml.safe_load((project / ".github/workflows/ci.yml").read_text())
    assert workflow["jobs"]["test"]["strategy"]["matrix"]["python-version"] == ["3.14"]


def test_ci_check_job_only_exists_when_there_is_something_to_check(tmp_path: Path) -> None:
    with_ruff = render(tmp_path / "with", features=["github_actions", "ruff"])
    without = render(tmp_path / "without", features=["github_actions"])

    assert "check" in yaml.safe_load((with_ruff / ".github/workflows/ci.yml").read_text())["jobs"]
    assert "check" not in yaml.safe_load((without / ".github/workflows/ci.yml").read_text())["jobs"]


def test_github_folder_merges_across_features(tmp_path: Path) -> None:
    """Several features write into .github/; none may clobber another."""
    project = render(
        tmp_path / "project",
        features=["github_actions", "docs"],
        agent_tools=["copilot"],
    )
    for path in [
        ".github/workflows/ci.yml",
        ".github/workflows/docs.yml",
        ".github/copilot-instructions.md",
    ]:
        assert (project / path).is_file(), f"{path} missing after merge"


def devcontainer_config(project: Path) -> dict:
    """Parse .devcontainer/devcontainer.json, which is JSONC: comments allowed."""
    import json
    import re

    text = (project / ".devcontainer/devcontainer.json").read_text()
    return json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE))


def test_devcontainer_is_parseable_and_matches_the_chosen_python(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["devcontainer"], python_version="3.11")

    config = devcontainer_config(project)
    assert "3-3.11-bookworm" in config["image"]
    assert config["postCreateCommand"] == "bash .devcontainer/setup.sh"


def test_devcontainer_setup_script_is_executable(tmp_path: Path) -> None:
    """Copier carries the mode across; without +x postCreateCommand fails."""
    project = render(tmp_path / "project", features=["devcontainer"])
    assert (project / ".devcontainer/setup.sh").stat().st_mode & 0o111


def test_devcontainer_setup_installs_what_was_selected(tmp_path: Path) -> None:
    with_hooks = render(tmp_path / "with", features=["devcontainer", "pre-commit"])
    bare = render(tmp_path / "bare", features=["devcontainer"])

    assert "pre-commit install" in (with_hooks / ".devcontainer/setup.sh").read_text()

    bare_text = (bare / ".devcontainer/setup.sh").read_text()
    assert "pre-commit" not in bare_text
    assert "uv sync" in bare_text


def test_devcontainer_extensions_follow_the_other_answers(tmp_path: Path) -> None:
    project = render(
        tmp_path / "project",
        features=["devcontainer", "ruff", "notebooks"],
        agent_tools=["copilot"],
    )

    extensions = devcontainer_config(project)["customizations"]["vscode"]["extensions"]
    assert {"charliermarsh.ruff", "ms-toolsai.jupyter", "GitHub.copilot"} <= set(extensions)

    bare = render(tmp_path / "bare", features=["devcontainer"], agent_tools=[])
    bare_extensions = devcontainer_config(bare)["customizations"]["vscode"]["extensions"]
    assert "charliermarsh.ruff" not in bare_extensions


def test_devcontainer_setup_script_is_valid_bash(tmp_path: Path) -> None:
    import shutil
    import subprocess

    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("no bash to check the script with")

    project = render(tmp_path / "project", features=["devcontainer", "pre-commit"])
    subprocess.run([bash, "-n", str(project / ".devcontainer/setup.sh")], check=True)


def test_setup_warns_that_wsl_on_arm_windows_cannot_install_psiqdk(tmp_path: Path) -> None:
    """WSL on an Arm PC is arm64 Linux, which PsiQDK's simulator has no binary for.

    Codespaces is the way out, so the README points there, but only when the
    project has a codespace section to point at.
    """
    on_github = (render(tmp_path / "github", features=["devcontainer"]) / "README.md").read_text()
    local = render(tmp_path / "local", use_github=False, features=["devcontainer"])

    github_setup = " ".join(setup_section(on_github).split())
    assert "not on an Arm Windows machine" in github_setup
    assert "use a [codespace](#or-skip-local-setup-entirely)" in github_setup
    assert "### Or skip local setup entirely" in on_github

    local_setup = " ".join(setup_section((local / "README.md").read_text()).split())
    assert "not on an Arm Windows machine" in local_setup
    assert "codespace" not in local_setup.lower()


def test_devcontainer_stays_on_the_free_codespaces_tier(tmp_path: Path) -> None:
    """A bigger default machine quietly spends a participant's quota twice as fast."""
    project = render(tmp_path / "project", features=["devcontainer"])
    assert devcontainer_config(project)["hostRequirements"]["cpus"] == 2


def test_notebook_renders_as_a_valid_notebook(tmp_path: Path) -> None:
    """Rendering must leave the JSON intact, or the file will not open at all."""
    project = render(tmp_path / "project", features=["notebooks"], package_name="demo_pkg")

    notebook = json.loads((project / "notebooks/quickstart.ipynb").read_text())
    assert notebook["nbformat"] == 4
    assert notebook["metadata"]["kernelspec"]["name"] == "python3"

    code = "\n".join(
        "".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"
    )
    assert "from demo_pkg.qubricks import" in code
    ast.parse(code), "a syntax error in a cell only shows up when someone runs it"


def test_shipped_notebook_carries_no_outputs(tmp_path: Path) -> None:
    """Outputs in the template would come from the maintainer's machine, not the participant's."""
    project = render(tmp_path / "project", features=["notebooks"])

    notebook = json.loads((project / "notebooks/quickstart.ipynb").read_text())
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == []
            assert cell["execution_count"] is None


def test_notebooks_are_tracked_but_their_diagrams_are_not(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["notebooks"])

    ignored = (project / ".gitignore").read_text()
    assert "notebooks/*.ipynb" not in ignored, "notebooks belong in git"
    assert "notebooks/*.svg" in ignored


def test_notebook_outputs_are_committed_not_stripped(tmp_path: Path) -> None:
    """The docs site renders notebooks as committed, so stripping would blank the pages."""
    project = render(tmp_path / "project", features=["pre-commit", "notebooks", "docs"])

    config = yaml.safe_load((project / ".pre-commit-config.yaml").read_text())
    assert "nbstripout" not in {h["id"] for repo in config["repos"] for h in repo["hooks"]}
    assert not any(dep.startswith("nbstripout") for dep in dev_dependencies(project))


def mkdocs_config(project: Path) -> dict:
    # mkdocs.yml is not plain YAML to a strict parser: the Material theme uses
    # tags like !!python/name. BaseLoader keeps everything as strings.
    return yaml.load((project / "mkdocs.yml").read_text(), Loader=yaml.BaseLoader)


def nav_pages(nav: list) -> list[str]:
    """Every page in a nav, flattening sections."""
    pages = []
    for entry in nav:
        for value in entry.values():
            pages.extend(nav_pages(value) if isinstance(value, list) else [value])
    return pages


@pytest.mark.parametrize("features", [["docs"], ["docs", "notebooks"]], ids=["docs", "with-notebooks"])
def test_docs_site_builds_its_nav_from_the_pages_it_ships(tmp_path: Path, features: list[str]) -> None:
    project = render(tmp_path / "project", features=features, project_name="Oracle Study")

    config = mkdocs_config(project)
    assert config["site_name"] == "Oracle Study"
    assert config["strict"] == "true", "a broken reference should fail the build"

    pages = nav_pages(config["nav"])
    assert {"plan.md", "progress.md"} <= set(pages), "handing over needs both on the site"
    for page in pages:
        assert (project / "docs" / page).is_file(), f"{page} is in the nav but not shipped"


def test_notebooks_reach_the_docs_only_when_both_features_are_on(tmp_path: Path) -> None:
    both = render(tmp_path / "both", features=["docs", "notebooks"])
    docs_only = render(tmp_path / "docs_only", features=["docs"])
    notebooks_only = render(tmp_path / "notebooks_only", features=["notebooks"])

    link = both / "docs/notebooks"
    assert link.is_symlink(), "a copy of notebooks/ would drift from the real one"
    assert os.readlink(link) == "../notebooks"
    assert "notebooks/quickstart.ipynb" in nav_pages(mkdocs_config(both)["nav"])
    assert any(dep.startswith("mkdocs-jupyter") for dep in dev_dependencies(both))
    assert ".cache/" in (both / ".gitignore").read_text().splitlines()

    assert not (docs_only / "docs/notebooks").exists()
    assert not (docs_only / "docs/notebooks").is_symlink()
    for project in (docs_only, notebooks_only):
        assert not any(dep.startswith("mkdocs-jupyter") for dep in dev_dependencies(project))


def test_docs_reference_page_points_at_the_package(tmp_path: Path) -> None:
    project = render(tmp_path / "project", features=["docs"], package_name="demo_pkg")
    assert "::: demo_pkg.qubricks" in (project / "docs/reference.md").read_text()


def test_docs_workflow_needs_github_actions_too(tmp_path: Path) -> None:
    """The docs workflow is CI, so it only exists alongside the other workflows."""
    alone = render(tmp_path / "alone", features=["docs"])
    with_ci = render(tmp_path / "with_ci", features=["docs", "github_actions"])

    assert not (alone / ".github/workflows/docs.yml").exists()
    assert (with_ci / ".github/workflows/docs.yml").is_file()


def test_docs_are_built_but_never_published(tmp_path: Path) -> None:
    """Publishing is the participant's call, and a private repository may not allow it."""
    project = render(
        tmp_path / "project", features=["docs", "github_actions"], github_owner="example-org"
    )

    workflow = yaml.safe_load((project / ".github/workflows/docs.yml").read_text())
    assert workflow["permissions"] == {"contents": "read"}
    assert list(workflow["jobs"]) == ["build"]
    assert "pages" not in (project / ".github/workflows/docs.yml").read_text()
    assert "site_url" not in (project / "mkdocs.yml").read_text()
