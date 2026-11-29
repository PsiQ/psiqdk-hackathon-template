# Changelog

Notable changes to the template. Generated projects move between these versions with
`copier update`.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Removed

- The docs workflow no longer deploys to GitHub Pages, and `mkdocs.yml` no longer
  sets a `github.io` `site_url`. The workflow still builds the site with `--strict`
  on every push and pull request. Publishing is left to each project: a deploy job
  failed on any repository without Pages enabled, which includes private
  repositories on free GitHub plans.

## 1.0.0 - 2026-11-29

First public release. See README.md for what a generated project contains.
