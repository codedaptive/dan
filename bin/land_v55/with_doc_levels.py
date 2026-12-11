"""with_doc_levels: a squash's message, carrying the Doc-Level lines of the commits it replaces.

A squash replaces its member commits, and the docs pass (stated_levels) reads the Doc-Level lines of the commits a
landing brings and the landing's --doc-level: a `Doc-Level:` line left in a member's description is lost there, and
the document is then judged from its declared API alone, which cannot see a behaviour change. So the squash's
message states, for each document the squash changes, the highest level any member or the message itself named; a
line for a document the squash leaves as it was (changed by one member, restored by another) is left out, since the
landing brings no change to that document.
"""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def with_doc_levels(message: str, members: str, changed: set[str] | None) -> str:
    """message, then after a blank line one Doc-Level line per document (sorted by path, the general line last) whose
    highest level over the Doc-Level lines of members and message together is not already stated by a line in message;
    message unchanged when there is nothing to add or remove. members is the member commits' descriptions, joined.
    changed is the collection of repo paths the squash changes, or None for no filtering: with it, a line naming a
    path not in changed is neither added nor kept in message (message's trailing newlines go with it); a line naming
    no path is kept."""
    def kept(path: str | None) -> bool:
        return changed is None or not path or path in changed

    lines = message.splitlines(keepends=True)
    staying = [line for line in lines if not (found := host.DOC_LEVEL.match(line)) or kept(found[1])]
    if len(staying) != len(lines):
        message = "".join(staying).rstrip("\n")
    highest = {}
    for path, level in host.DOC_LEVEL.findall(f"{members}\n{message}"):
        if kept(path):
            highest[path] = max(highest.get(path, 0), host.LEVELS.index(level.lower()))
    stated = {(path, level.lower()) for path, level in host.DOC_LEVEL.findall(message)}
    added = [f"Doc-Level: {path} {host.LEVELS[rank]}" if path else f"Doc-Level: {host.LEVELS[rank]}"
             for path, rank in sorted(highest.items(), key=lambda item: (not item[0], item[0]))
             if (path, host.LEVELS[rank]) not in stated]
    if not added:
        return message
    return message.rstrip("\n") + "\n\n" + "\n".join(added)
