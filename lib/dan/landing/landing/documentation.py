from __future__ import annotations

from dan.landing.comment_only.changes import diff_code_files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def code_read_docs(team: Team, paths: list[str]) -> list[str]:
    """SPEC v5.5 §8 step 5 (ffcf73df): the paths, in their order, that are documents (ending with one of the team's
    docs_only_suffixes, default .md) under a code_read_docs prefix (default ["roles/"]). The code reads documents
    under these prefixes, so a change to one is code (decision c3b0047b)."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    prefixes = tuple(team.c("code_read_docs", ["roles/"]))
    return [path for path in paths if path.endswith(docs) and path.startswith(prefixes)]


# Spec and rule documents take the request crew (SPEC v5.5:119, Orc #6555, #6607), so doc-fix, a fix with no crew,
# refuses them, but not as code: each is a fix-forward for its owner, filed once the work order has landed (v5.4) or
# is published (v5.5) (doc_fix_crew_refusal). Fixed folders, not a [land] setting: code_read_docs stays the
# setting G7 and comment_only_squash read, and does not widen or narrow these.
_CREW_DOCS = ("docs/design/", "rules/")


def doc_fix_crew_docs(team: Team, paths: list[str]) -> list[str]:
    """The paths, in their order and once each, that are crew documents: documents (the team's docs_only_suffixes,
    default .md) under _CREW_DOCS, less the code-read documents (code_read_docs; doc-fix refuses those as code)."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code_read = set(code_read_docs(team, paths))
    crew = [path for path in paths if path not in code_read and path.endswith(docs) and path.startswith(_CREW_DOCS)]
    return list(dict.fromkeys(crew))


def doc_fix_crew_refusal(facts: dict) -> str | None:
    """Why doc-fix refuses the crew documents facts["crew"] lists (doc_fix_crew_docs), or None when it lists none.

    A spec or rule document's words govern work (under v5.5 it takes the request crew), so doc-fix refuses it, but not
    as code: it holds nothing, and the reviewer files it as a fix-forward for its owner (Orc #6607). When it is filed
    depends on the flow facts["v55"] names: under v5.4 (SPEC v5.4:61) once the work order has landed, under v5.5
    (SPEC v5.5:92, :119) after it is published (G8). doc-fix then commits nothing, so the text also names every file
    it left uncommitted (the crew documents, then the tree's whole delta facts.get("changed", []), once each) and
    tells Kong to revert the spec or rule edits and run doc-fix again for the rest."""
    if not facts.get("crew"):
        return None
    why, when = (
        ("which take the request crew (SPEC v5.5:119)", "after the work order is published")
        if facts.get("v55") is True
        else ("whose words govern work (SPEC v5.4:61)", "once the work order has landed")
    )
    uncommitted = dict.fromkeys([*facts["crew"], *facts.get("changed", [])])
    return (
        f"{facts['wo']}: changes spec or rule documents, {why}: this is not "
        "a finding now and the work order does not go back for them; each is a fix-forward for the file's owner: "
        f"file it with `finding` {when}:\n  "
        + "\n  ".join(facts["crew"])
        + "\ndoc-fix committed nothing; files left uncommitted:\n  "
        + "\n  ".join(uncommitted)
        + "\nKong: revert the spec or rule edits (never yours to fix) and run doc-fix again for the rest."
    )


def comment_only_squash(ports: LandingPorts, team: Team, commit: str, base: str | None = None) -> bool:
    """SPEC v5.5 §8 step 5: the squash changes something and only comments, by diff_code_files against `base`, or
    without it against its parent (the origin it was made on or moved onto). Documents (the team's docs_only_suffixes,
    default .md) count as comments, except the code-read documents (code_read_docs: under a code_read_docs prefix,
    default ["roles/"]): the code reads those files, so a change to one is code. A file in a language with no rule
    counts as code. An unreadable squash is not comment-only."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    try:
        found = diff_code_files(ports, team.repo, base or f"{commit}^", commit, docs)
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    if found is None or not found[0] or found[1]:
        return False
    return not code_read_docs(team, found[0])
