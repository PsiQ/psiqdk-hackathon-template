"""The non-interactive commands in the docs are run, not just read.

Every manual test of this template answered the questions interactively, so the
documented `--defaults` path was never exercised and the docs drifted from the
behaviour. These tests extract the commands from the Markdown and run them.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from .conftest import TEMPLATE_ROOT

DOCS = ["README.md", "CONTRIBUTING.md"]

# The only template the docs may tell anyone to copy from. Copier records the
# source it was given as `_src_path` in the generated `.copier-answers.yml`, so
# whatever the docs show is committed to every participant's repository.
PUBLIC_TEMPLATE_URL = "gh:PsiQ/psiqdk-hackathon-template"

# A fenced bash block, captured without its fences.
BASH_BLOCK = re.compile(r"```bash\n(.*?)```", re.DOTALL)

# The `$(git config ...)` substitutions the docs use to fill in the author. The
# commands run without a shell, so the test expands these itself rather than
# depending on the git identity of whatever machine runs it.
GIT_CONFIG = re.compile(r"\$\(git config ([\w.]+)\)")
GIT_IDENTITY = {"user.name": "Ada Lovelace", "user.email": "ada@example.com"}
NO_GIT_IDENTITY = {"user.name": "", "user.email": ""}


def documented_copier_commands(doc: str, git_identity: dict[str, str]) -> list[list[str]]:
    """The non-interactive `copier copy` invocations in one Markdown file.

    Only commands carrying `--defaults` are returned: everything else expects a
    human at the keyboard and cannot be run unattended. `git_identity` is what
    each `$(git config ...)` in them expands to.
    """
    text = (TEMPLATE_ROOT / doc).read_text()
    commands = []
    for block in BASH_BLOCK.findall(text):
        for line in block.replace("\\\n", " ").splitlines():
            if "copier copy" in line and "--defaults" in line:
                line = GIT_CONFIG.sub(lambda m: git_identity[m[1]], line)
                commands.append(shlex.split(line))
    return commands


def documented_copier_sources(doc: str) -> list[str]:
    """Every template a `copier copy` in one Markdown file reads from.

    Unlike the commands above this includes the interactive invocations, because
    the source is what ends up in participants' projects whether or not the
    command can be run unattended. It is the next-to-last word: Copier takes the
    source and the destination as its two positional arguments, in that order.
    """
    text = (TEMPLATE_ROOT / doc).read_text()
    sources = []
    for block in BASH_BLOCK.findall(text):
        for line in block.replace("\\\n", " ").splitlines():
            if "copier copy" in line:
                sources.append(shlex.split(line)[-2])
    return sources


def all_documented_commands(git_identity: dict[str, str]) -> list[tuple[str, list[str]]]:
    return [
        (doc, command) for doc in DOCS for command in documented_copier_commands(doc, git_identity)
    ]


def run_documented(command: list[str], dst: Path) -> subprocess.CompletedProcess[str]:
    args = command[command.index("copy") + 1 : -1]
    # Point the command at the working copy rather than the remote or `.`, so a
    # test run covers uncommitted changes and needs no network. `gh:` is a
    # shorthand Copier expands to a GitHub URL, so it has to be swapped too.
    args = [
        str(TEMPLATE_ROOT) if arg.startswith(("git+", "gh:")) or arg == "." else arg
        for arg in args
    ]
    if "--vcs-ref" not in args:
        args = ["--vcs-ref", "HEAD", *args]
    return subprocess.run(
        [sys.executable, "-m", "copier", "copy", *args, str(dst)],
        capture_output=True,
        text=True,
    )


def test_the_docs_show_a_non_interactive_invocation() -> None:
    """Guards the tests below: deleting the examples must not quietly pass."""
    assert all_documented_commands(GIT_IDENTITY), "no documented --defaults command left to check"


@pytest.mark.parametrize("doc", DOCS)
def test_the_docs_copy_only_from_the_public_template(doc: str) -> None:
    """Any other source would be committed to every project generated this way.

    Participants cannot reach a private URL, and one that worked once stays in
    `.copier-answers.yml`, where `copier update` keeps using it.
    """
    sources = documented_copier_sources(doc)

    assert sources, f"{doc} documents no copier copy command"
    for source in sources:
        assert source in (PUBLIC_TEMPLATE_URL, "."), f"{doc} copies the template from {source}"


@pytest.mark.parametrize(
    ("doc", "command"),
    all_documented_commands(GIT_IDENTITY),
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_documented_non_interactive_command_succeeds(
    doc: str, command: list[str], tmp_path: Path
) -> None:
    """`--defaults` alone is not enough: `project_name` has no default.

    The docs must show the form that actually works, so this runs what they
    show. Against the old wording it fails with `Question "project_name" is
    required`.
    """
    result = run_documented(command, tmp_path / "proj")

    assert result.returncode == 0, f"{doc} documents a command that fails:\n{result.stderr}"
    assert (tmp_path / "proj/pyproject.toml").is_file()


@pytest.mark.parametrize(
    ("doc", "command"),
    all_documented_commands(NO_GIT_IDENTITY),
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_documented_command_without_a_git_identity_says_how_to_set_one(
    doc: str, command: list[str], tmp_path: Path
) -> None:
    """With no name in git, `$(git config user.name)` passes an empty answer.

    That must stop the run before anything is written, with the command that
    fixes it, rather than producing a project with a blank author.
    """
    result = run_documented(command, tmp_path / "proj")

    assert result.returncode != 0
    assert "git config --global user.name" in result.stderr
    assert not (tmp_path / "proj/pyproject.toml").exists()
