from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def squash_hunks(team: Team, commit: str) -> dict[str, list[tuple[int, int]]]:
    """The lines the commit changes, by file: each hunk of `git diff -U0 <commit>^ <commit>` as its new side's
    (first, last) line; a hunk that only deletes is (n, n) at the new-side line it sits at. A deleted file keys by its
    old path. File headers are read only between a `diff --git` line and the file's first hunk, so a removed line
    that reads like one is not taken for it."""
    hunks: dict[str, list[tuple[int, int]]] = {}
    path, header = None, False
    for text in host.out(team.repo, "diff", "-U0", f"{commit}^", commit).splitlines():
        if text.startswith("diff --git "):
            header = True
        elif header and text.startswith(("--- a/", "+++ b/")):
            path = text[len("--- a/"):]
        elif text.startswith("@@"):
            header = False
            first, count = host.re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", text).groups()
            hunks.setdefault(path, []).append((int(first), int(first) + max(int(count or 1), 1) - 1))
    return hunks
