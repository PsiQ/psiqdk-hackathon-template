"""The shipped licence texts are the real ones, byte for byte.

A licence that has been reflowed, truncated or quietly edited is worse than no
licence, and nobody reads 202 lines of Apache-2.0 in review. So each `LICENSE` the
template renders is compared character for character against a vendored copy of the
text as its publisher distributes it, with only the copyright fields filled in. The
vendored copies are under `reference_licenses/`; see the README there.

The reference for each licence is whoever actually publishes it: apache.org for
Apache-2.0, and SPDX for MIT and BSD-3-Clause, which have no single upstream
publisher.

`test_vendored_reference_matches_upstream` re-downloads each source, so the vendored
copies cannot drift from what they claim to be. It runs with the other network tests,
and skips rather than fails when a publisher's host cannot be reached at all.
"""

from __future__ import annotations

import difflib
import io
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from .conftest import render

REFERENCE_DIR = Path(__file__).parent / "reference_licenses"

# Where each reference text came from, and where the network test re-fetches it.
SPDX_VERSION = "v3.29.0"
SPDX_TEXT = "https://raw.githubusercontent.com/spdx/license-list-data/{v}/text/{id}.txt"
SOURCES: dict[str, str] = {
    "MIT": SPDX_TEXT.format(v=SPDX_VERSION, id="MIT"),
    "BSD-3-Clause": SPDX_TEXT.format(v=SPDX_VERSION, id="BSD-3-Clause"),
    "Apache-2.0": "https://www.apache.org/licenses/LICENSE-2.0.txt",
}

YEAR = "2026"
AUTHOR = "Ada Lovelace"

# The fields the publisher leaves for the licensor, and what the template puts there.
# Anything else left in angle brackets is caught by test_no_placeholder_is_left_behind.
PLACEHOLDERS: dict[str, dict[str, str]] = {
    "MIT": {"<year>": YEAR, "<copyright holders>": AUTHOR},
    "BSD-3-Clause": {"<year>": YEAR, "<owner>": AUTHOR},
    "Apache-2.0": {"[yyyy] [name of copyright owner]": f"{YEAR} {AUTHOR}"},
}


def expected_text(license_id: str) -> str:
    """The publisher's text with the copyright fields filled in as the template fills them."""
    text = (REFERENCE_DIR / f"{license_id}.txt").read_text(encoding="utf-8")
    for placeholder, value in PLACEHOLDERS[license_id].items():
        text = text.replace(placeholder, value)
    return text


@pytest.mark.parametrize("license_id", sorted(SOURCES))
def test_rendered_license_is_the_published_text(tmp_path: Path, license_id: str) -> None:
    """What a participant publishes is the licence itself, not a paraphrase of it."""
    project = render(tmp_path / "project", license=license_id, author_name=AUTHOR)
    rendered = (project / "LICENSE").read_text(encoding="utf-8")
    expected = expected_text(license_id)

    if rendered != expected:
        diff = difflib.unified_diff(
            expected.splitlines(),
            rendered.splitlines(),
            SOURCES[license_id],
            "rendered LICENSE",
            lineterm="",
        )
        pytest.fail(f"{license_id} is not the published text:\n" + "\n".join(diff))


@pytest.mark.parametrize("license_id", sorted(SOURCES))
def test_no_placeholder_is_left_behind(license_id: str) -> None:
    """A field the publisher expects filled must not ship to a participant unfilled.

    This guards the substitution map: if a reference text is updated and a field is
    renamed, the comparison above must not pass with that field quietly unfilled.
    """
    text = expected_text(license_id)
    left = [
        found
        for found in re.findall(r"<[^<>\n]{3,}>|\[[^\[\]\n]{3,}\]", text)
        if "://" not in found  # the texts cite their own URLs in angle brackets
    ]
    assert left == [], f"unfilled placeholders in {license_id}: {left}"


def fetch_or_skip(url: str, attempts: int = 2) -> str:
    """The text at `url`, skipping the test if the host cannot be reached at all.

    An HTTP error still fails: a 404 or 403 means the publisher moved or refused the
    file, which is exactly the drift this check exists to catch.
    """
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=10) as response:  # noqa: S310
                return response.read().decode("utf-8")
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == attempts:
                pytest.skip(f"{url} unreachable after {attempts} attempts: {error}")
    raise ValueError("attempts must be at least 1")


@pytest.mark.skipif(
    os.environ.get("RUN_INTEGRATION") != "1",
    reason="set RUN_INTEGRATION=1 to check the vendored licence texts against upstream",
)
@pytest.mark.parametrize("license_id", sorted(SOURCES))
def test_vendored_reference_matches_upstream(license_id: str) -> None:
    """The vendored copies are what the publisher serves today, byte for byte."""
    url = SOURCES[license_id]
    upstream = fetch_or_skip(url)

    local = (REFERENCE_DIR / f"{license_id}.txt").read_text(encoding="utf-8")
    assert local == upstream, f"reference_licenses/{license_id}.txt no longer matches {url}"


def fake_urlopen(monkeypatch: pytest.MonkeyPatch, *outcomes: Exception | str) -> list[str]:
    """Make each urlopen call take the next outcome: raise it, or serve it as the body."""
    calls: list[str] = []
    queue = list(outcomes)

    def urlopen(url: str, timeout: float) -> io.BytesIO:
        calls.append(url)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return io.BytesIO(outcome.encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return calls


UNREACHABLE = urllib.error.URLError(OSError(101, "Network is unreachable"))


def test_fetch_skips_when_the_host_stays_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_urlopen(monkeypatch, UNREACHABLE, UNREACHABLE)
    with pytest.raises(pytest.skip.Exception, match="unreachable after 2 attempts"):
        fetch_or_skip("https://example.org/licence.txt")
    assert len(calls) == 2


def test_fetch_retries_once_after_a_blip(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_urlopen(monkeypatch, TimeoutError("timed out"), "licence text")
    assert fetch_or_skip("https://example.org/licence.txt") == "licence text"
    assert len(calls) == 2


def test_fetch_fails_on_an_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 404 means the publisher moved the file: that is drift, not a network blip."""
    url = "https://example.org/licence.txt"
    calls = fake_urlopen(monkeypatch, urllib.error.HTTPError(url, 404, "Not Found", None, None))
    with pytest.raises(urllib.error.HTTPError):
        fetch_or_skip(url)
    assert len(calls) == 1
