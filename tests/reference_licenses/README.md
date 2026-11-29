# Reference licence texts

Verbatim copies of the three licence texts the template can write, taken from whoever
publishes each licence:

| File | Source |
| --- | --- |
| `MIT.txt` | SPDX [license-list-data](https://github.com/spdx/license-list-data) `v3.29.0` |
| `BSD-3-Clause.txt` | SPDX `license-list-data` `v3.29.0` |
| `Apache-2.0.txt` | <https://www.apache.org/licenses/LICENSE-2.0.txt> |

MIT and BSD-3-Clause have no single upstream publisher, so SPDX is the reference.
Apache publishes its own canonical file, so that is used directly.

`tests/test_license_text.py` compares every rendered `LICENSE` against these byte for
byte, and with `RUN_INTEGRATION=1` re-downloads each source to check these copies have
not drifted. A source whose host cannot be reached is retried once and then skipped,
so a skip in CI means that source went unchecked; an HTTP error such as a 404 still
fails. Do not edit them by hand: re-download from the URL above, and let the tests say
whether anything in the licence text actually changed.
