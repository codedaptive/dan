from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# One line for a folder's @: "edits" when it holds changes, else "empty", then each parent's commit ID, first first.
_AT = 'if(empty, "empty", "edits") ++ " " ++ parents.map(|c| c.commit_id()).join(" ")'


def release_set_folders(team: Team, name: str, records: list[dict]) -> None:
    """Take the request records that carry v55_set == name out of the landing set, when the set ends or drops their
    zone (cmd_set); held records too. A folder that is a jj workspace of the team has its @ read, which snapshots an
    unsaved edit into it. On a partner merge (more than one parent) @ goes onto its first parent, the request's own
    side (wo_cut_folder and set_join put it first): an empty @ is replaced by a new change there, and an @ holding
    edits is rebased there with them. Edits that conflict off the partner merge are never discarded: @ is rebased back
    onto its original parents, which gives back its tree, and the record keeps v55_set, with one line naming the work
    order and its folder (the set itself may already be gone). Otherwise the record loses v55_set, partners and
    merge_parents and is saved, with one line; a folder that is gone only has its record's keys dropped. A jj failure,
    or an @ still conflicted after the rebase back, exits 1 (jj_failures)."""
    records = [rec for rec in records if rec.get("v55_set") == name]
    if not records:
        return
    cfg = host.jj_config(team)
    with host.jj_failures(f"set {name}"):
        for rec in records:
            tree = host.Path(rec["tree"])
            if host.jj_workspace_of(team, tree) and not _onto_own_side(tree, cfg):
                print(f"set {name}: {rec['wo']} stays stamped with set {name}: its uncommitted edits in {tree} "
                      "conflict off the partner merge; commit them, then join")
                continue
            for key in ("v55_set", "partners", "merge_parents"):
                rec.pop(key, None)
            team.save_wo(rec)
            print(f"set {name}: {rec['wo']} taken out of the set")


def _onto_own_side(tree: Path, cfg) -> bool:
    """Put the folder's @ on its first parent when it is a partner merge; False when its edits conflict there, with
    @ rebased back onto all its parents. A rebase back that still leaves @ conflicted raises JjError."""
    jj = host.codeteam_jj
    state, *parents = jj._log(tree, "@", _AT, cfg, None).split()
    if len(parents) < 2:
        return True
    if state == "empty":
        jj._jj(["new", parents[0]], tree, cfg, None)
        return True
    jj._jj(["rebase", "-r", "@", "-o", parents[0]], tree, cfg, None)
    if jj._log(tree, "@", "conflict", cfg, None) == "false":
        return True
    # Rebasing back onto the same parents cancels the conflict terms, so @ holds its original tree again. No op log
    # undo: the repo's newest operation may be another folder's or zone's.
    jj._jj(["rebase", "-r", "@", *(arg for p in parents for arg in ("-o", p))], tree, cfg, None)
    if jj._log(tree, "@", "conflict", cfg, None) != "false":
        raise jj.JjError(f"{tree}: @ is still conflicted after its rebase back onto the partner merge")
    return False
