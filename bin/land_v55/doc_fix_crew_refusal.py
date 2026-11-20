from __future__ import annotations


def doc_fix_crew_refusal(facts: dict) -> str | None:
    """Why doc-fix refuses the crew documents facts["crew"] lists (doc_fix_crew_docs), or None when it lists none.

    A spec or rule document takes the request crew (SPEC v5.5:119), so doc-fix refuses it, but not as code: it holds
    nothing, and the reviewer files it as a fix-forward for its owner once the work order is published (Orc #6607).
    doc-fix then commits nothing, so the text also names every file it left uncommitted (the crew documents, then the
    tree's whole delta facts.get("changed", []), once each) and tells Kong to revert the spec or rule edits and run
    doc-fix again for the rest."""
    if not facts.get("crew"):
        return None
    uncommitted = dict.fromkeys([*facts["crew"], *facts.get("changed", [])])
    return (f"{facts['wo']}: changes spec or rule documents, which take the request crew (SPEC v5.5:119): this is not "
            "a finding now and the work order does not go back; each is a fix-forward for the file's owner: file it "
            "with `finding` after the work order is published:\n  " + "\n  ".join(facts["crew"])
            + "\ndoc-fix committed nothing; files left uncommitted:\n  " + "\n  ".join(uncommitted)
            + "\nKong: revert the spec or rule edits (never yours to fix) and run doc-fix again for the rest.")
