from __future__ import annotations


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
    why, when = (("which take the request crew (SPEC v5.5:119)", "after the work order is published")
                 if facts.get("v55") is True
                 else ("whose words govern work (SPEC v5.4:61)", "once the work order has landed"))
    uncommitted = dict.fromkeys([*facts["crew"], *facts.get("changed", [])])
    return (f"{facts['wo']}: changes spec or rule documents, {why}: this is not "
            "a finding now and the work order does not go back for them; each is a fix-forward for the file's owner: "
            f"file it with `finding` {when}:\n  " + "\n  ".join(facts["crew"])
            + "\ndoc-fix committed nothing; files left uncommitted:\n  " + "\n  ".join(uncommitted)
            + "\nKong: revert the spec or rule edits (never yours to fix) and run doc-fix again for the rest.")
