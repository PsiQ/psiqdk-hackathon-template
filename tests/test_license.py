"""The licence choice, which defaults to writing no licence at all."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from .conftest import render

LICENSES = ["MIT", "Apache-2.0", "BSD-3-Clause"]

# Who owns the template itself, as its README states.
TEMPLATE_COPYRIGHT_HOLDER = "PsiQuantum, Corp."


def test_template_copyright_holder_stays_out_of_projects(rendered_case: Path) -> None:
    """A participant's project is theirs, so the template's copyright line stays behind."""
    for path in rendered_case.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert TEMPLATE_COPYRIGHT_HOLDER not in text, f"{path} names the template's owner"


def test_default_writes_no_license(rendered: Path) -> None:
    """Silence is the safe default: participants opt in to sharing rights."""
    assert not (rendered / "LICENSE").exists()

    data = tomllib.loads((rendered / "pyproject.toml").read_text())
    assert "license" not in data["project"]
    assert "license-files" not in data["project"]


def test_default_readme_warns_that_nobody_may_reuse_it(rendered: Path) -> None:
    readme = re.sub(r"\s+", " ", (rendered / "README.md").read_text())
    assert "no licence file" in readme
    assert "all rights reserved" in readme, "the consequence must be named, not implied"
    assert "copier update" in readme


@pytest.mark.parametrize("license_id", LICENSES)
def test_choosing_a_license_writes_it(tmp_path: Path, license_id: str) -> None:
    project = render(tmp_path / "project", license=license_id, author_name="Ada Lovelace")

    text = (project / "LICENSE").read_text()
    assert len(text.splitlines()) > 5, "licence text looks truncated"
    assert "<year>" not in text and "[yyyy]" not in text, "placeholder left unfilled"
    assert "Ada Lovelace" in text
    assert "2026" in text


@pytest.mark.parametrize("license_id", LICENSES)
def test_license_is_declared_in_pyproject(tmp_path: Path, license_id: str) -> None:
    project = render(tmp_path / "project", license=license_id)

    data = tomllib.loads((project / "pyproject.toml").read_text())
    assert data["project"]["license"] == license_id
    assert data["project"]["license-files"] == ["LICENSE"]
    # PEP 639 metadata needs a build backend that understands it.
    assert data["build-system"]["requires"] == ["hatchling>=1.27"]


@pytest.mark.parametrize("license_id", LICENSES)
def test_license_readme_names_the_choice(tmp_path: Path, license_id: str) -> None:
    project = render(tmp_path / "project", license=license_id)
    assert f"Released under the {license_id} licence" in (project / "README.md").read_text()
