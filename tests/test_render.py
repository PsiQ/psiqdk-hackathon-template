"""The template renders, and what it produces is well formed."""

from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

import pytest

from .conftest import render

# Files that only exist to build and document the template, and so must never
# reach a generated project. Named individually because a generated project has
# its own `tests/` directory.
MAINTAINER_ONLY = [
    "copier.yml",
    "CONTRIBUTING.md",
    ".github/workflows/template-tests.yml",
    ".github/workflows/template-nightly.yml",
    "CHANGELOG.md",
    "tests/test_render.py",
    "tests/conftest.py",
    "tests/test_generated_project.py",
    "template",
]

# Everything a generated project is allowed to depend on. A generated project
# must install from default PyPI with no extra configuration, so this list is an
# allowlist: a new dependency has to be added here, and shown to be public,
# before it can ship.
PUBLIC_DEPENDENCIES = ["psiqdk>=2.5.0"]
PUBLIC_DEV_DEPENDENCIES = ["pytest>=8", "numpy>=1.26"]
# The opt-in feature tools, all on PyPI. Which of them appear depends on the
# answers, so they are allowed on top of the baseline rather than required;
# tests/test_features.py pins each one to the feature that pulls it in.
PUBLIC_FEATURE_DEV_DEPENDENCIES = [
    "ruff==0.14.4",
    "pre-commit>=4",
    "pyright>=1.1.390",
    "ipykernel>=6.29",
    "mkdocs-material>=9.5",
    "mkdocstrings[python]>=0.27",
    "mkdocs-jupyter>=0.25",
]


def test_renders_every_case(rendered_case: Path) -> None:
    assert (rendered_case / "pyproject.toml").is_file()
    assert (rendered_case / "README.md").is_file()


def test_each_render_is_a_private_copy(tmp_path: Path) -> None:
    """Renders are cached, so one test's edits must never reach another's project."""
    first = render(tmp_path / "first")
    (first / "README.md").write_text("edited\n")
    (first / "pyproject.toml").unlink()

    second = render(tmp_path / "second")
    assert (second / "README.md").read_text() != "edited\n"
    assert (second / "pyproject.toml").is_file()


def test_package_shell_is_laid_out(tmp_path: Path) -> None:
    project = render(tmp_path / "project", project_name="Fermi Hubbard GSEE")
    package = project / "src" / "fermi_hubbard_gsee"

    assert (package / "__init__.py").is_file()
    assert (package / "py.typed").is_file(), "py.typed makes the package type-checkable"
    assert (package / "qubricks" / "example.py").is_file()
    assert (project / "tests" / "test_example.py").is_file()


def test_package_imports_use_the_chosen_package_name(tmp_path: Path) -> None:
    """A stale package name here produces a project that cannot import itself."""
    project = render(tmp_path / "project", project_name="Fermi Hubbard GSEE")

    qubricks_init = (project / "src" / "fermi_hubbard_gsee" / "qubricks" / "__init__.py").read_text()
    assert "from fermi_hubbard_gsee.qubricks.example import" in qubricks_init

    test_file = (project / "tests" / "test_example.py").read_text()
    assert "from fermi_hubbard_gsee.qubricks import" in test_file


def test_dependencies_are_exactly_the_public_set(rendered_case: Path) -> None:
    """Equality, not absence: anything not on the allowlist fails, named or not."""
    data = tomllib.loads((rendered_case / "pyproject.toml").read_text())
    assert data["project"]["dependencies"] == PUBLIC_DEPENDENCIES

    dev = data["dependency-groups"]["dev"]
    baseline = len(PUBLIC_DEV_DEPENDENCIES)
    assert dev[:baseline] == PUBLIC_DEV_DEPENDENCIES
    assert set(dev[baseline:]) <= set(PUBLIC_FEATURE_DEV_DEPENDENCIES)


def test_resolution_uses_default_pypi_only(rendered_case: Path) -> None:
    """No configured index means uv resolves from PyPI, which everyone can reach."""
    data = tomllib.loads((rendered_case / "pyproject.toml").read_text())
    uv_config = data.get("tool", {}).get("uv", {})
    assert not {"index", "sources", "index-url", "extra-index-url"} & set(uv_config)
    assert list(rendered_case.rglob("uv.toml")) == []
    assert list(rendered_case.rglob("pip.conf")) == []


@pytest.mark.parametrize("python_version", ["3.11", "3.12", "3.13", "3.14"])
def test_python_version_reaches_pyproject(tmp_path: Path, python_version: str) -> None:
    project = render(tmp_path / "project", python_version=python_version)

    data = tomllib.loads((project / "pyproject.toml").read_text())
    assert data["project"]["requires-python"] == f">={python_version}"
    assert (project / ".python-version").read_text().strip() == python_version


def test_background_folder_is_laid_out(rendered_case: Path) -> None:
    """Agents are pointed at these folders by name, so they must all exist."""
    background = rendered_case / "background"
    assert (background / "README.md").is_file()
    for subfolder in ("proposal", "papers", "notes", "data", "code"):
        assert (background / subfolder).is_dir(), f"missing {subfolder}/"
        assert (background / subfolder / ".gitkeep").is_file(), (
            f"{subfolder}/ needs a placeholder, or git will not track it"
        )


def test_background_readme_documents_every_subfolder(rendered: Path) -> None:
    readme = (rendered / "background" / "README.md").read_text()
    for subfolder in ("proposal/", "papers/", "notes/", "data/", "code/"):
        assert subfolder in readme


def test_project_readme_points_at_the_background_folder(rendered: Path) -> None:
    """The README and AGENTS.md must name the same folder the template creates."""
    readme = (rendered / "README.md").read_text()
    assert "background/README.md" in readme
    assert "Read `AGENTS.md` and everything in `background/`" in readme


def test_project_readme_points_at_the_progress_log(tmp_path: Path) -> None:
    """Participants should know where to look to catch up on what agents did."""
    without = (render(tmp_path / "without", features=[]) / "README.md").read_text()
    with_docs = (render(tmp_path / "with", features=["docs"]) / "README.md").read_text()
    assert "`PROGRESS.md`" in without
    assert "`docs/progress.md`" in with_docs


def test_project_readme_points_at_the_plan(tmp_path: Path) -> None:
    """Participants should know where the plan is, to take over a step or hand one on."""
    without = (render(tmp_path / "without", features=[]) / "README.md").read_text()
    with_docs = (render(tmp_path / "with", features=["docs"]) / "README.md").read_text()
    assert "`PLAN.md`" in without
    assert "`docs/plan.md`" in with_docs


@pytest.mark.parametrize(
    "features,log,plan",
    [([], "PROGRESS.md", "PLAN.md"), (["docs"], "docs/progress.md", "docs/plan.md")],
    ids=["without-docs", "with-docs"],
)
def test_git_union_merges_the_log_but_not_the_plan(
    tmp_path: Path, features: list[str], log: str, plan: str
) -> None:
    """Branches each append to the log, so keeping both sides is always right.

    The plan's status lines are edited in place, where a union merge would keep
    both versions of a line instead of flagging the conflict.
    """
    project = render(tmp_path / "project", features=features)
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)

    def merge_attribute(path: str) -> str:
        result = subprocess.run(
            ["git", "check-attr", "merge", "--", path],
            cwd=project, check=True, capture_output=True, text=True,
        )
        return result.stdout.strip().rsplit(": ", 1)[-1]

    assert merge_attribute(log) == "union"
    assert merge_attribute(plan) == "unspecified"


def test_gitignore_guards_large_data_but_not_the_folder(rendered: Path) -> None:
    gitignore = (rendered / ".gitignore").read_text()
    assert "background/data/**/*.h5" in gitignore
    assert "\nbackground/\n" not in gitignore, "the whole folder must stay tracked"
    assert ".venv/" in gitignore


def test_wheel_packages_point_at_the_src_layout(tmp_path: Path) -> None:
    project = render(tmp_path / "project", project_name="Fermi Hubbard GSEE")
    data = tomllib.loads((project / "pyproject.toml").read_text())
    assert data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == [
        "src/fermi_hubbard_gsee"
    ]


# GitHub Actions uses `${{ expr }}` for its own variables, so these files are
# expected to contain braces that Jinja deliberately passed through.
BRACES_ALLOWED = {"ci.yml", "docs.yml"}


def test_no_unrendered_jinja(rendered_case: Path) -> None:
    """A stray `{{` means a variable was renamed in copier.yml but not here."""
    for path in rendered_case.rglob("*"):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if path.name not in BRACES_ALLOWED:
            assert "{{" not in text, f"unrendered Jinja in {path}"
        assert "{%" not in text, f"unrendered Jinja tag in {path}"
        assert not path.name.endswith(".jinja"), f"unrendered filename: {path}"


def test_excludes_maintainer_files(rendered: Path) -> None:
    for name in MAINTAINER_ONLY:
        assert not (rendered / name).exists(), f"{name} leaked into the project"


def test_answers_file_is_written(rendered: Path) -> None:
    """`copier update` needs this file, so it must be present and committed."""
    answers = (rendered / ".copier-answers.yml").read_text()
    assert "project_name: Test Project" in answers
    assert "_src_path:" in answers


def test_pyproject_is_valid_toml(rendered_case: Path) -> None:
    data = tomllib.loads((rendered_case / "pyproject.toml").read_text())
    assert data["project"]["name"]
    assert data["project"]["authors"]


def test_identity_answers_reach_pyproject(tmp_path: Path) -> None:
    project = render(
        tmp_path / "project",
        project_name="Fermi Hubbard GSEE",
        description="Ground state energy estimation.",
        author_name="Ada Lovelace",
        author_email="ada@example.com",
        github_owner="example-org",
    )
    data = tomllib.loads((project / "pyproject.toml").read_text())
    assert data["project"]["name"] == "fermi-hubbard-gsee"
    assert data["project"]["description"] == "Ground state energy estimation."
    assert data["project"]["authors"] == [{"name": "Ada Lovelace", "email": "ada@example.com"}]
    assert data["project"]["urls"]["Repository"].endswith("example-org/fermi-hubbard-gsee")


@pytest.mark.parametrize(
    "name,expected_slug,expected_package",
    [
        ("Magic State Cultivation", "magic-state-cultivation", "magic_state_cultivation"),
        ("QPE for H2O!", "qpe-for-h2o", "qpe_for_h2o"),
        ("Surface_Code Decoder", "surface-code-decoder", "surface_code_decoder"),
    ],
)
def test_slug_and_package_derived_from_name(
    tmp_path: Path, name: str, expected_slug: str, expected_package: str
) -> None:
    """Participants should be able to accept the derived defaults unchanged."""
    project = render(tmp_path / "project", project_name=name)
    answers = (project / ".copier-answers.yml").read_text()
    assert f"project_slug: {expected_slug}" in answers
    assert f"package_name: {expected_package}" in answers


@pytest.mark.parametrize(
    "answers",
    [
        {"project_slug": "Has Spaces"},
        {"project_slug": "-leading-hyphen"},
        {"package_name": "has-hyphens"},
        {"package_name": "1_leading_digit"},
        {"author_name": "  "},
        {"author_email": ""},
        {"author_email": "not-an-email"},
    ],
    ids=[
        "slug-spaces",
        "slug-hyphen",
        "package-hyphens",
        "package-digit",
        "blank-author",
        "blank-email",
        "email-no-at",
    ],
)
def test_invalid_answers_are_rejected(tmp_path: Path, answers: dict) -> None:
    with pytest.raises(ValueError, match="Validation error"):
        render(tmp_path / "project", **answers)
