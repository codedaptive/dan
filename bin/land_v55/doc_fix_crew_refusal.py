from __future__ import annotations


def doc_fix_crew_refusal(facts: dict) -> str | None:
    """Why doc-fix refuses the crew documents facts["crew"] lists (doc_fix_crew_docs), or None when it lists none.

    A spec or rule document takes the request crew (SPEC v5.5:119), so doc-fix refuses it, but not as code: it holds
    nothing, and the reviewer files it as a fix-forward for its owner once the work order is published (Orc #6607)."""
    if not facts.get("crew"):
        return None
    return (f"{facts['wo']}: changes spec or rule documents, which take the request crew (SPEC v5.5:119): this is not "
            "a finding now and the work order does not go back; each is a fix-forward for the file's owner: file it "
            "with `finding` after the work order is published:\n  " + "\n  ".join(facts["crew"]))
