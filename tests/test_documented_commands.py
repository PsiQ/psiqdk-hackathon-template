"""The non-interactive commands in the docs are run, not just read.

Every manual test of this template answered the questions interactively, so the
documented `--defaults` path was never exercised and the docs drifted from the
behaviour. These tests extract the commands from the Markdown and run them.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from .conftest import TEMPLATE_ROOT, render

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


def commands_before_copier_update(text: str) -> list[list[str]]:
    """For each `copier update` in one Markdown file, the lines its bash block runs first."""
    runs = []
    for block in BASH_BLOCK.findall(text):
        lines = [line for line in block.replace("\\\n", " ").splitlines() if line.strip()]
        for index, line in enumerate(lines):
            if "copier update" in line.split("#")[0]:
                runs.append(lines[:index])
    return runs


def git_env(tmp_path: Path) -> dict[str, str]:
    """A fixed git identity, and none of this machine's git config, such as commit signing."""
    empty_config = tmp_path / "gitconfig"
    empty_config.touch()
    return {
        **os.environ,
        "GIT_CONFIG_GLOBAL": str(empty_config),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": GIT_IDENTITY["user.name"],
        "GIT_AUTHOR_EMAIL": GIT_IDENTITY["user.email"],
        "GIT_COMMITTER_NAME": GIT_IDENTITY["user.name"],
        "GIT_COMMITTER_EMAIL": GIT_IDENTITY["user.email"],
    }


def git(*args: str, cwd: Path, env: dict[str, str]) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=True
    ).stdout


def project_after_setup(path: Path, env: dict[str, str]) -> Path:
    """A committed project with an edit in progress and the `uv.lock` that `uv sync` wrote."""
    path.mkdir()
    git("init", cwd=path, env=env)
    (path / "README.md").write_text("first\n")
    git("add", "-A", cwd=path, env=env)
    git("commit", "-m", "chore: start", cwd=path, env=env)
    (path / "README.md").write_text("edited\n")
    (path / "uv.lock").write_text("version = 1\n")
    return path


@pytest.mark.parametrize("doc", ["README.md", "generated README.md"])
def test_commands_before_copier_update_leave_a_clean_tree(doc: str, tmp_path: Path) -> None:
    """Copier refuses to update while `git status` lists anything, untracked files included.

    Every project has an untracked file straight after setup, because `uv sync`
    writes `uv.lock` after the first commit. `git commit -a` and `git stash` both
    leave it behind, so whatever a doc runs before `copier update` must stage it.
    """
    if doc == "generated README.md":
        text = (render(tmp_path / "rendered") / "README.md").read_text()
    else:
        text = (TEMPLATE_ROOT / doc).read_text()
    runs = commands_before_copier_update(text)
    assert runs, f"{doc} documents no copier update"

    env = git_env(tmp_path)
    for number, before in enumerate(runs):
        assert before, f"{doc} runs copier update without committing first"
        project = project_after_setup(tmp_path / f"project-{number}", env)
        for command in before:
            subprocess.run(command, shell=True, cwd=project, env=env, capture_output=True, check=True)
        left = git("status", "--porcelain", cwd=project, env=env)
        assert left == "", f"{doc} leaves this for copier update to refuse:\n{left}"
