"""Review documents."""


def doc_fix_reviewer(row: dict | None, session: str | None) -> str | None:
    """None when `session` is a pending reviewer of the pending Stage 3 review `row`; else the refusal text."""
    if not session:
        return "set CODETEAM_SESSION to your session name"
    if not row or row.get("stage") != 3 or row.get("state") != "pending":
        return f"{(row or {}).get('wo') or 'it'} has no pending approval review"
    if row.get("reviewers", {}).get(session) != "pending":
        return f"{session} is not a pending approval reviewer of {row['wo']}"
    return None


def _listed(head: str, paths: list[str]) -> str:
    return head + "\n  " + "\n  ".join(paths)


def doc_fix_refusal(facts: dict) -> str | None:
    """The first reason doc-fix refuses the delta `facts` describe, or None when it may commit.

    facts: "wo", "branch", "on_branch" (HEAD is the branch and no merge is under way), "head", "tip" (the reviewed
    tip), "changed" (changed or new files), "outside" (those outside the zone's walls), "code" (those D412 reads as code,
    less the test moves into integration or validation), and optionally "unit_moves" (the paths of tests moved into the
    unit group).
    """
    wo = facts["wo"]
    if not facts["on_branch"]:
        return f"{wo}: its tree is not on its branch {facts['branch']} (a land's set merge?); put it back first"
    if facts["head"] != facts["tip"]:
        return (f"{wo}: its tree's HEAD {facts['head'][:10]} is not its reviewed tip {facts['tip'][:10]}; "
                "doc-fix commits only on the reviewed tip")
    if not facts["changed"]:
        return f"{wo}: nothing to commit"
    if facts["outside"]:
        return _listed(f"{wo}: changes files outside its zone (walls):", facts["outside"])
    if facts.get("unit_moves"):
        return _listed(f"{wo}: moves tests into the unit group (code in v1: no landing step runs one unit test without "
                       "a build; file it as a finding):", facts["unit_moves"])
    if facts["code"]:
        return _listed(f"{wo}: not comment- or doc-only (D412 reads these as code; file them as findings):",
                       facts["code"])
    return None


def doc_fix_message(message: str, reviewer: str) -> str:
    """`message` without trailing whitespace, then the doc-fix trailers; ValueError for a blank message."""
    if not message.strip():
        raise ValueError("a doc-fix commit needs a message")
    return message.rstrip() + "\n\nMade-By: codeteam-land doc-fix\n" + f"Doc-fix-by: {reviewer}\n"


def _entry_holds(entry: dict, wo: str, old: str) -> bool:
    if "tips" in entry:
        return [wo, old] in entry["tips"]
    return entry.get("wo") == wo and entry.get("tip") == old


def _move_entry(entry: dict, wo: str, old: str, new: str) -> None:
    if "tips" in entry:
        entry["tips"] = [[wo, new] if member == [wo, old] else member for member in entry["tips"]]
    if entry.get("wo") == wo and entry.get("tip") == old:
        entry["tip"] = new


def move_doc_fix_tip(rec: dict, entry: dict, row: dict, partner_rows: list[dict],
                     old: str, new: str, new_files: list[str]) -> None:
    """Rewrite tip `old` to `new` for work order `rec` in rec, entry, row and partner_rows, in place."""
    wo = rec["wo"]
    if rec.get("tip") != old or row.get("tip") != old or not _entry_holds(entry, wo, old):
        raise ValueError(f"{wo}: a record does not hold tip {old}")
    rec["tip"] = new
    files = rec.setdefault("files", [])
    for path in new_files:
        if path not in files:
            files.append(path)
    rec.setdefault("doc_fixes", []).append(new)
    _move_entry(entry, wo, old, new)
    row["tip"] = new
    for partner in partner_rows:
        for item in partner.get("with", []):
            if item.get("wo") == wo:
                item["tip"] = new
