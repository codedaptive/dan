from __future__ import annotations

import re

_HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@")


def without_positions(diff: str) -> str:
    """The diff without its `index ` lines and with each hunk header's line numbers dropped (leaving `@@ @@` and the
    section text after it), split on "\\n" only, as git ends diff lines: a patch moved onto another parent keeps its
    text, not its blobs or line numbers."""
    return "\n".join(
        _HUNK_HEADER.sub("@@ @@", line, count=1)
        for line in diff.split("\n")
        if not line.startswith("index ")
    )
