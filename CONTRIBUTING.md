# Contributing to the PsiQDK Hackathon Template

This repository is a [Copier](https://copier.readthedocs.io/) template. If you are
here to *use* the template, read [README.md](README.md) instead.

## Layout

| Path | Purpose |
| --- | --- |
| `copier.yml` | The questions, their defaults and their validators |
| `template/` | The generated project. Everything here is copied; nothing else is |
| `tests/` | Renders the template and checks the result |
| `.github/workflows/` | Runs those tests, on every change and nightly |

The `_subdirectory: template` setting in `copier.yml` is what keeps this README, the
tests and the CI config out of generated projects.

## Working on it

```bash
uv sync
uv run pytest
```

To look at a real render while you work:

```bash
uv run copier copy --defaults --vcs-ref HEAD \
  --data project_name="Demo Project" \
  --data author_name="$(git config user.name)" \
  --data author_email="$(git config user.email)" \
  . "$(mktemp -d)/proj"
```

Without `--vcs-ref HEAD`, Copier renders the newest tag and silently ignores your
changes. Tests pass it too, so they render the working copy, uncommitted changes
included. Copier warns about this and the warning is filtered in `pyproject.toml`.

## Conventions

- Files that need rendering end in `.jinja`; the suffix is stripped on output. Files
  without it are copied verbatim, which matters for anything containing `{{`.
- Filenames are rendered whether or not they carry the suffix, so a path like
  `src/{{ package_name }}/__init__.py.jinja` works.
- Conditional files use the `{% if %}` filename trick, for example
  `{% if 'docs' in features %}mkdocs.yml{% endif %}.jinja`. Copier skips a file whose
  rendered name is empty.
- No Copier `_tasks`. Tasks run arbitrary code, so they force participants to pass
  `--trust`, and we would rather not teach that habit. The README tells people to run
  `git init` and `uv sync` themselves.

## Licence texts

The three `LICENSE` templates are verbatim copies of the published texts, and
`tests/test_license_text.py` compares every rendered `LICENSE` against a vendored
copy of its source byte for byte. Never hand-edit a licence: see
[tests/reference_licenses/README.md](tests/reference_licenses/README.md) for where
each text comes from and how to refresh it.

## Adding a question or a feature

1. Add the question to `copier.yml`, with `help` written for someone who has not seen
   the template before, and a `validator` if a wrong answer would produce a broken
   project.
2. Add or update the files under `template/`.
3. Extend `RENDER_CASES` in `tests/conftest.py` so CI renders the new combination,
   and add assertions to `tests/test_render.py`.
4. Add a row to the options reference table in `README.md`.
5. Note it in `CHANGELOG.md`.

## Keeping the PsiQDK floor current

Generated projects pin `psiqdk>=<floor>`, where the floor lives in one place:
`psiqdk_min_version` in `copier.yml`. Raising it is a compatibility decision, so
edit that line by hand, note it in `CHANGELOG.md` and cut a tag.

The policy is **stable releases only**: a participant installing from public PyPI
will not get a release candidate, and pinning a version they cannot resolve breaks
`uv sync` for everyone.

## CI

Two workflows run the tests in this repository. Generated projects get their own CI;
see the `github_actions` option.

| Workflow | When it runs | Jobs |
| --- | --- | --- |
| `.github/workflows/template-tests.yml` | Every push to `main` and every pull request | `render`, the whole suite; `integration`, which installs PsiQDK from PyPI into a generated project and re-downloads the licence texts |
| `.github/workflows/template-nightly.yml` | Every night at 03:00 UTC | `latest-psiqdk`, the integration suite against the newest PsiQDK, on the default Python and on the newest one offered. A failure means a PsiQDK release broke the example or the generated tests: fix the template before a participant hits it |

Generated projects pin `psiqdk>=<floor>` with no upper bound, so `uv sync` already
resolves to whatever is newest on PyPI. Running the integration suite nightly is what
turns "PsiQDK released a breaking change" into a failure here rather than in a
participant's first hour.

Either workflow can be run by hand from the **Actions** tab, which is how to check a
nightly fix without waiting for the schedule.

GitHub turns off scheduled workflows in a public repository after 60 days with no
activity, so the nightly stops by itself once commits stop, and nothing fails to
tell you. Before an event, check it is still on and re-enable it if not:

```bash
gh workflow list --all                    # the nightly should be "active"
gh workflow enable template-nightly.yml
```

## Releasing

Generated projects track the template by tag, so cut a tag when a change is ready for
participants. First give the release a version: turn `## Unreleased` in `CHANGELOG.md`
into `## <version> - <date>`, set the same version in `pyproject.toml`, and run
`uv lock`. A test checks that the two versions agree. Then tag the commit:

```bash
git tag -a v1.1.0 -m "..." && git push origin v1.1.0
```

`copier update` moves a project to the newest tag, which is why the template should
not sit permanently on untagged commits.
