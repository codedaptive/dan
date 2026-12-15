from __future__ import annotations

import json
import re
from pathlib import Path

import dan.landing.landing.membership as landing_membership
from dan.landing.folders.index import index_root
from dan.paths.landing import WITHOUT_RECEIPTS
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.graph import CODEGRAPH_LIMIT, codegraph_complete
from dan.zone.storage import is_file

# Each pattern's group is the missing item's name. rustc quotes it in backticks; a failure copied by hand may not, so
# the bare forms read the word after the error's own phrase. E0599 has its own phrase ("no method named", "no
# associated item named", "no function or associated item named", "no variant or associated item named"); the general
# form takes the first backticked name for E0425, E0433 and E0412.
_PATTERNS = (
    r"error\[E0599\]: no (?:method|(?:\w+ or )?associated item) named `?(\w+)",
    r"error\[E0(?:425|433|412)\]:[^`]*?`([^`]+)`",
    r"error\[E0(?:425|433|412)\]: cannot find \w+ (\w+)",
    r"error\[E0(?:425|433|412)\]: failed to resolve: use of undeclared (?:type|crate or module|module|crate) (\w+)",
    r"cannot import name ['\"]?(\w+)",
    r"has no attribute ['\"]?(\w+)",
)


def missing_name(failure: str) -> str | None:
    """The name of the item a G7 failure says cannot be found (SPEC v5.5 §8 step 3, "A failure that names a missing
    item"): rustc's E0425, E0433, E0412 or E0599, or Python's "cannot import name" or "has no attribute", with the name
    quoted or bare, anywhere in the text (with or without a leading `<path>:<line>`). None for any other failure."""
    for pattern in _PATTERNS:
        if found := re.search(pattern, failure):
            return found.group(1)
    return None


def removed_name_members(ports: LandingPorts, team: Team, rec: dict, name: str) -> list[str]:
    """The change IDs, in batch order (landing_members), of the members whose diff removes a line holding name as a
    whole word (SPEC v5.5 §8 step 3, "A failure that names a missing item"): a `-` line of a hunk in
    `git diff -U0 <commit>^ <commit>`, read as squash_hunks reads it. A member that also adds the name elsewhere still
    counts: the spec takes each squash with a removed line holding the name."""
    word = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")
    return [
        member["change_id"]
        for member in landing_membership.landing_members(rec)
        if any(word.search(line) for line in _removed_lines(ports, team, member["commit"]))
    ]


def _squash_diff(ports: LandingPorts, team: Team, commit: str) -> list[str]:
    """A generated receipt can name a failing symbol or file without changing its source."""
    patch = ports.git_history.patch(str(team.repo), f"{commit}^", commit, paths=WITHOUT_RECEIPTS, context=0)
    return patch.decode(errors="surrogateescape").splitlines()


def _removed_lines(ports: LandingPorts, team: Team, commit: str) -> list[str]:
    """The lines the commit removes, without their `-`. A file's `--- a/` or `--- /dev/null` header comes before its
    first hunk, so only lines inside a hunk are read: a removed line that reads like a header is still taken."""
    removed, in_hunk = [], False
    for text in _squash_diff(ports, team, commit):
        if text.startswith("diff --git "):
            in_hunk = False
        elif text.startswith("@@"):
            in_hunk = True
        elif in_hunk and text.startswith("-"):
            removed.append(text[1:])
    return removed


def function_ranges(
    ports: LandingPorts, team: Team, folder: Path, path: str, line: int
) -> list[tuple[str, int, int]] | None:
    """The innermost function or method of `path` enclosing `line` in the CodeGraph index under the root index_root
    picks, as [(name, first line, last line)]: of the enclosing ones, the latest start, and on a tie the earliest end.
    [] when none encloses it. The index is read directly: the file's symbol listing (`node --symbols-only`) and
    `callees -j` give start lines only, and `query -j`, which has end lines, is a fuzzy name search, one call per
    function.
    None when the chosen index cannot answer: its .codegraph is a symlink, its database is not a file or cannot be
    checked (os.path answers False on an error such as a permission denial), the read fails, or the index has
    no node for `path`."""
    index = index_root(ports, team, folder) / ".codegraph"
    db = index / "codegraph.db"
    if ports.files.is_link(index) or not is_file(db, ports=ports):
        return None
    rows = ports.backup.nodes(db, path)
    if not rows:
        return None
    enclosing = [
        (start, -end, name)
        for kind, name, start, end in rows
        if kind in ("function", "method") and start <= line <= end
    ]
    if not enclosing:
        return []
    start, end, name = max(enclosing)
    return [(name, start, -end)]


def failing_test_callees(
    ports: LandingPorts, team: Team, folder: Path, path: str, line: int
) -> list[tuple[str, int]] | None:
    """The callees, as (file path, start line), that the CodeGraph index under the root index_root picks (the CLI's
    `-p`) gives for the innermost function enclosing path:line (function_ranges), over every definition the CLI
    returns; [] when no function encloses it.
    None when CodeGraph cannot answer completely: function_ranges gives None; the call fails or exits non-zero; the
    answer is not JSON; codegraph_complete says it is not whole (at the top level or in any definition:
    "truncated" not exactly false, "total" not an int, or fewer callees than its total; or "definitions" not a list);
    or a callee lacks filePath or has a startLine that int() rejects."""
    ranges = function_ranges(ports, team, folder, path, line)
    if not ranges:
        return ranges
    try:
        r = ports.run_tool(
            [
                ports.graph,
                "callees",
                ranges[0][0],
                "-f",
                path,
                "-j",
                "-l",
                str(CODEGRAPH_LIMIT),
                "-p",
                str(index_root(ports, team, folder)),
            ]
        )
        answer = json.loads(r.stdout)
        if r.returncode != 0 or not codegraph_complete(answer, "callees"):
            return None
        return [
            (callee["filePath"], int(callee["startLine"]))
            for definition in answer["definitions"]
            for callee in definition["callees"]
        ]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def squash_hunks(ports: LandingPorts, team: Team, commit: str) -> dict[str, list[tuple[int, int]]]:
    """The lines the commit changes, by file: each hunk of `git diff -U0 <commit>^ <commit>` as its new side's
    (first, last) line; a hunk that only deletes is (n, n) at the new-side line it sits at. A deleted file keys by its
    old path. File headers are read only between a `diff --git` line and the file's first hunk, so a removed line
    that reads like one is not taken for it."""
    hunks: dict[str, list[tuple[int, int]]] = {}
    path, header = None, False
    for text in _squash_diff(ports, team, commit):
        if text.startswith("diff --git "):
            header = True
        elif header and text.startswith(("--- a/", "+++ b/")):
            path = text[len("--- a/") :]
        elif text.startswith("@@"):
            header = False
            first, count = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", text).groups()
            hunks.setdefault(path, []).append((int(first), int(first) + max(int(count or 1), 1) - 1))
    return hunks
