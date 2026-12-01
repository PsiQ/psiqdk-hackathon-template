# Changelog

Notable changes to the template. Generated projects move between these versions with
`copier update`.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## 1.4.1 - 2026-12-01

### Changed

- The `github_owner`, `features`, `license` and `agent_tools` questions are now
  shorter.

## 1.4.0 - 2026-11-30

### Added

- Generated projects now have a `background/code/` folder for code a team already
  has, such as Qiskit circuits or classical scripts. `AGENTS.md` tells agents to read
  it to learn what the project computes and to check results against it, but to
  rebuild the work in PsiQDK rather than import it, and to ask before running it or
  adding its dependencies. Ruff and the pre-commit whitespace hooks skip the folder,
  so the code stays as the team wrote it, and the README's security-review prompt
  now covers it.
- `AGENTS.md` now tells agents to do each plan step on a branch of its own, never
  to commit code straight to the default branch, and to ask before merging.

### Changed

- The README now explains how to open a terminal and pick a folder before the first
  command, and that `my-project` stands for your own folder name.
- The README now walks Windows users through installing WSL 2, and gives Arm
  Windows and arm64 Linux users a complete Codespaces route, including installing
  uv in PowerShell. Step 4 now covers signing in with `gh auth login` and naming
  the repository after `project_slug`, so the project's GitHub links work.
- The `project_slug` question is now just the repository name, since the folder is
  named on the command line, and the GitHub question is one sentence.

## 1.3.0 - 2026-11-30

### Added

- With both the `docs` and `notebooks` features on, the notebooks in `notebooks/` are
  now pages of the docs site. mkdocs-jupyter renders them with the outputs they were
  committed with; the build does not run them. `docs/notebooks` is a symlink to
  `notebooks/`, the quickstart is in the nav, and `AGENTS.md` asks agents to add each
  new notebook to the nav.
- Generated projects now keep a step-by-step plan next to the progress log, in
  `PLAN.md`, or on the docs site as `docs/plan.md`. `AGENTS.md` tells agents to
  agree the plan before writing code. Each step has a permanent ID, a status naming
  who has it and on which branch, and a "Done when" check written before the work
  starts. Steps are claimed on the default branch, and only added, split or dropped
  there, so people and agents working in parallel can hand work over cleanly.
- Generated projects now have a `.gitattributes` that union-merges the progress
  log, so two branches that each add entries no longer conflict when merged
  locally. `AGENTS.md` explains what to do when GitHub's merge button still
  reports a conflict.
- Generated projects keep their default test run fast. `uv run pytest` now skips
  tests marked `@pytest.mark.slow`, rejects misspelt marks, and ends by listing any
  test that took 2 seconds or more. `-m slow` runs the slow tests and `-m ""` runs
  everything, which is what CI now does.
- A "Keep the loop tight" section in the generated `AGENTS.md`. It tells agents
  which checks to run while iterating, which before each commit, and which only
  when they are relevant. It also sets a 30-second budget for the default suite,
  explains when to shrink a test or mark it slow, and asks for at least one fast
  test per qubrick and filter.
- Guidance in that section on expensive runs, in tests, scripts and notebooks
  alike. Agents develop statevector simulations and resource estimates at the
  smallest useful instance, run large instances only when a result rests on them,
  and time a run at smaller sizes first and ask before starting one that could
  take more than a few minutes. They start sweeps coarse, and record each expensive
  run so nobody repeats it.

### Changed

- Notebooks are now committed with their outputs. The `notebooks` feature no longer
  installs nbstripout or adds its pre-commit hook, and `AGENTS.md`, the README and
  the quickstart ask for a notebook to be rerun from a fresh kernel before it is
  committed.
- Progress log entries in generated projects now carry a timestamp with a timezone
  offset, taken from `date` rather than the agent's guess, and a subtitle naming the
  person and the agent (tool and model) who did the work and the commit it
  describes. `AGENTS.md` now has agents commit the work after each task, then
  commit the log entry separately, since an entry cannot name the commit that
  contains it. A plan step's change of status goes in the work commit. The
  generated README describes all of this.

## 1.2.1 - 2026-11-30

### Changed

- Generated projects now cover filters as well as qubricks, for compilation
  research. `AGENTS.md` explains where compilation happens, links the filter
  pipeline, compilation pipeline and custom filter docs, asks for evidence that a
  transforming filter preserves behaviour, and asks for the filter pipeline behind
  every resource number. The README, the results page and the notebook follow suit.
- The generated `background/README.md` now gives a Markdown proposal template to copy
  into `proposal/proposal.md`, in place of the list of five things a proposal should
  answer. Step 5 of this README includes the same template, for participants who
  arrive without a written proposal.
- Step 6 of this README now explains where a project-local skill install puts its
  files, and gives the command to commit them: the `skills-lock.json` file and
  every agent's `skills/` folder, and nothing else.

### Removed

- Step 6 of this README no longer advises skimming each skill's `SKILL.md` before
  installing it.

## 1.2.0 - 2026-11-29

### Fixed

- The command to run before `copier update`, in both READMEs, is now
  `git add -A && git commit -m "wip"`. The old `git commit -am "wip"` left new files
  behind, including the `uv.lock` that `uv sync` writes after the first commit, and
  Copier refuses to update while any file is uncommitted.
- `uv run pre-commit run --all-files` now passes on a freshly generated project. The
  whitespace hook no longer strips the space that ends the first line of the
  published BSD-3-Clause text, and codespell no longer flags the devcontainer spec's
  URL.
- The generated README now warns that WSL on an Arm Windows machine is arm64 Linux,
  where PsiQDK cannot be installed, and points at a codespace when the project has
  one.
- This README now says the skills installer in step 6 needs Node.js 22.20 or later.

### Changed

- Generated projects pin ruff to the exact version their pre-commit hook runs,
  `ruff==0.14.4`, so the hook and `uv run ruff format` can no longer disagree about
  formatting.
- The Python version question now says PsiQDK documents 3.11 to 3.13, and that 3.14
  also works.
- The template now needs Copier 9.19.1 or later, the version it is tested on.
  `uvx copier` already fetches the newest.

### Added

- This README names the template's copyright holder. Generated projects are
  unaffected.

## 1.1.0 - 2026-11-29

### Changed

- With the `pre-commit` feature on, the generated README's setup steps now include
  `uv run pre-commit install`, and so does step 3 of this README. It was only
  mentioned under "Checks" and in the features table, so the hook usually never
  got installed.

### Removed

- The docs workflow no longer deploys to GitHub Pages, and `mkdocs.yml` no longer
  sets a `github.io` `site_url`. The workflow still builds the site with `--strict`
  on every push and pull request. Publishing is left to each project: a deploy job
  failed on any repository without Pages enabled, which includes private
  repositories on free GitHub plans.

## 1.0.0 - 2026-11-29

First public release. See README.md for what a generated project contains.
