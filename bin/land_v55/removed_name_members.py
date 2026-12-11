from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def removed_name_members(team: Team, rec: dict, name: str) -> list[str]:
    """The change IDs, in batch order (landing_members), of the members whose diff removes a line holding name as a
    whole word (SPEC v5.5 §8 step 3, "A failure that names a missing item"): a `-` line of a hunk in
    `git diff -U0 <commit>^ <commit>`, read as squash_hunks reads it. A member that also adds the name elsewhere still
    counts: the spec takes each squash with a removed line holding the name."""
    word = host.re.compile(rf"(?<!\w){host.re.escape(name)}(?!\w)")
    return [member["change_id"] for member in host.landing_members(rec)
            if any(word.search(line) for line in _removed_lines(team, member["commit"]))]


def _removed_lines(team: Team, commit: str) -> list[str]:
    """The lines the commit removes, without their `-`. A file's `--- a/` or `--- /dev/null` header comes before its
    first hunk, so only lines inside a hunk are read: a removed line that reads like a header is still taken."""
    removed, in_hunk = [], False
    for text in host.out(team.repo, "diff", "-U0", f"{commit}^", commit).splitlines():
        if text.startswith("diff --git "):
            in_hunk = False
        elif text.startswith("@@"):
            in_hunk = True
        elif in_hunk and text.startswith("-"):
            removed.append(text[1:])
    return removed
