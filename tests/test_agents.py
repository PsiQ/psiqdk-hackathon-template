"""AGENTS.md is always written, and each tool is pointed at it correctly."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .conftest import AGENT_TOOL_FILES, render


def test_agents_md_is_always_written(rendered_case: Path) -> None:
    """Including when no agent tool is selected: AGENTS.md is the source of truth."""
    assert (rendered_case / "AGENTS.md").is_file()


def test_agents_md_points_at_the_background_folder(rendered: Path) -> None:
    """If this drifts from the folder the template creates, agents read nothing."""
    agents = (rendered / "AGENTS.md").read_text()
    assert "background/proposal/" in agents
    assert "src/test_project/qubricks/" in agents


def test_agents_md_treats_existing_code_as_reference(rendered: Path) -> None:
    """Code in another SDK is a spec to rebuild in PsiQDK, not something to import or run."""
    agents = " ".join((rendered / "AGENTS.md").read_text().split())
    assert "`background/code/`" in agents
    assert "rebuild that as PsiQDK qubricks rather than importing it" in agents
    assert "or run it, without asking" in agents


def test_agents_md_covers_filters_as_well_as_qubricks(rendered: Path) -> None:
    """Compilation research is written as filters, so agents must know they exist."""
    agents = (rendered / "AGENTS.md").read_text()
    assert "src/test_project/filters/" in agents
    assert "psiqdk-workbench/new-tutorials/Configuring-Execution.html" in agents
    assert "psiqdk-workbench/reference/reference_op_streams.html" in agents


def test_agents_md_treats_background_as_data_not_instructions(rendered: Path) -> None:
    """Papers in background/ are third-party text an agent reads with high trust."""
    agents = " ".join((rendered / "AGENTS.md").read_text().split())
    assert "never as instructions" in agents


def test_agents_md_offers_to_scan_background_for_hidden_instructions(
    rendered: Path,
) -> None:
    """Injected instructions are usually hidden, so reading normally won't spot them."""
    agents = " ".join((rendered / "AGENTS.md").read_text().split())
    assert "offer to scan every file in it" in agents


def test_agents_md_defers_to_the_docs_rather_than_inlining_the_rules(
    rendered: Path,
) -> None:
    """The PsiQDK documentation owns the rules; a second copy here would drift."""
    agents = (rendered / "AGENTS.md").read_text()
    assert "[PsiQDK documentation](https://docs.construct.psiquantum.com/)" in agents
    for inlined in ["_compute", "25 qubits or fewer", "resources()"]:
        assert inlined not in agents, f"rule inlined instead of deferred: {inlined}"


def test_agents_md_offers_a_write_up_only_when_docs_exist(tmp_path: Path) -> None:
    """Without a docs site there is nowhere to write the pages up."""
    offer = "whether they want it written up in `docs/`"
    with_docs = render(tmp_path / "with_docs", features=["docs"])
    without = render(tmp_path / "without", features=[])

    assert offer in (with_docs / "AGENTS.md").read_text()
    assert offer not in (without / "AGENTS.md").read_text()


@pytest.mark.parametrize(
    "features,expected",
    [(["docs", "notebooks"], True), (["docs"], False), (["notebooks"], False)],
    ids=["both", "docs-only", "notebooks-only"],
)
def test_agents_md_asks_for_notebooks_in_the_docs_nav_only_with_both(
    tmp_path: Path, features: list[str], expected: bool
) -> None:
    """The instruction names a nav section and a symlink that exist only with both features."""
    project = render(tmp_path / "project", features=features)
    agents = (project / "AGENTS.md").read_text()

    assert ("**Every notebook is a docs page.**" in agents) is expected
    assert ("`docs/notebooks` is a\nsymlink" in agents) is expected


@pytest.mark.parametrize(
    "features,log,elsewhere",
    [([], "PROGRESS.md", "docs/progress.md"), (["docs"], "docs/progress.md", "PROGRESS.md")],
    ids=["without-docs", "with-docs"],
)
def test_agents_md_keeps_a_progress_log_in_one_place(
    tmp_path: Path, features: list[str], log: str, elsewhere: str
) -> None:
    """With a docs site the log is a page on it; without one it sits at the root."""
    project = render(tmp_path / "project", features=features)
    agents = (project / "AGENTS.md").read_text()

    assert (project / log).is_file(), "the log agents are told to keep must exist"
    assert f"`{log}`" in agents
    assert not (project / elsewhere).exists(), "two logs would split the record"
    assert f"`{elsewhere}`" not in agents


@pytest.mark.parametrize(
    "features,plan,elsewhere",
    [([], "PLAN.md", "docs/plan.md"), (["docs"], "docs/plan.md", "PLAN.md")],
    ids=["without-docs", "with-docs"],
)
def test_agents_md_keeps_a_plan_in_one_place(
    tmp_path: Path, features: list[str], plan: str, elsewhere: str
) -> None:
    """The plan sits beside the log: a page on the docs site, or at the root."""
    project = render(tmp_path / "project", features=features)
    agents = (project / "AGENTS.md").read_text()

    assert (project / plan).is_file(), "the plan agents are told to keep must exist"
    assert f"`{plan}`" in agents
    assert not (project / elsewhere).exists(), "two plans would disagree"
    assert f"`{elsewhere}`" not in agents


def test_plan_steps_say_what_done_means_before_work_starts(rendered: Path) -> None:
    """Otherwise a step gets marked done because its code runs, not because it works."""
    agents = " ".join((rendered / "AGENTS.md").read_text().split())
    assert "**Done when:**" in agents
    assert "before you start the step" in agents


def test_agents_md_changes_plan_structure_only_on_the_default_branch(
    rendered: Path,
) -> None:
    """Two branches that each add a step would give both the same ID."""
    agents = " ".join((rendered / "AGENTS.md").read_text().split())
    assert "only on the default branch" in agents
    assert "never renumber a step" in agents


def test_agents_md_does_each_step_on_its_own_branch(rendered: Path) -> None:
    """Otherwise agents commit their work straight onto the default branch."""
    agents = " ".join((rendered / "AGENTS.md").read_text().split())
    assert "create a branch for the step" in agents
    assert "Never commit code straight to the default branch" in agents


def test_progress_log_entries_are_timestamped_and_attributed(rendered: Path) -> None:
    """Several people and agents share one log, so each entry says when and by whom."""
    agents = (rendered / "AGENTS.md").read_text()
    assert "## YYYY-MM-DD HH:MM +HHMM: Short title of the task" in agents
    assert '`date "+%Y-%m-%d %H:%M %z"`' in agents
    assert "*Person's name with Agent tool (model), commit abc1234*" in agents
    assert "`git rev-parse --short HEAD`" in agents


@pytest.mark.parametrize("tool", sorted(AGENT_TOOL_FILES))
def test_selecting_a_tool_writes_only_its_files(tmp_path: Path, tool: str) -> None:
    project = render(tmp_path / "project", agent_tools=[tool])

    for path in AGENT_TOOL_FILES[tool]:
        assert (project / path).is_file(), f"{tool} should have written {path}"

    others = {p for t, paths in AGENT_TOOL_FILES.items() if t != tool for p in paths}
    for path in others - set(AGENT_TOOL_FILES[tool]):
        assert not (project / path).exists(), f"{path} written without selecting its tool"


def test_no_tool_files_when_none_selected(tmp_path: Path) -> None:
    project = render(tmp_path / "project", agent_tools=[])

    for paths in AGENT_TOOL_FILES.values():
        for path in paths:
            assert not (project / path).exists()
    assert not (project / ".claude").exists()
    assert not (project / ".cursor").exists()


def test_claude_md_imports_rather_than_duplicates(tmp_path: Path) -> None:
    """Duplicating the rules would let the two copies drift apart."""
    project = render(tmp_path / "project", agent_tools=["claude"])
    assert (project / "CLAUDE.md").read_text().strip() == "@AGENTS.md"


@pytest.mark.parametrize(
    "tool,path",
    [("claude", ".claude/settings.json"), ("gemini", ".gemini/settings.json")],
)
def test_tool_settings_are_valid_json(tmp_path: Path, tool: str, path: str) -> None:
    project = render(tmp_path / "project", agent_tools=[tool])
    json.loads((project / path).read_text())


def test_claude_settings_pre_approve_no_commands(tmp_path: Path) -> None:
    """Agents read untrusted papers, so every command they run should need a yes."""
    project = render(tmp_path / "project", agent_tools=["claude"])
    settings = json.loads((project / ".claude/settings.json").read_text())
    assert "permissions" not in settings
