from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# One line for a folder's @: "edits" when it holds changes, else "empty", then each parent's commit ID, first first.
_AT = 'if(empty, "empty", "edits") ++ " " ++ parents.map(|c| c.commit_id()).join(" ")'
# One line per commit: its commit ID, its change ID, then each parent's commit ID, first first.
_LINEAGE = 'commit_id ++ " " ++ change_id ++ " " ++ parents.map(|c| c.commit_id()).join(" ") ++ "\\n"'


def release_set_folders(team: Team, name: str, records: list[dict]) -> None:
    """Take the request records that carry v55_set == name out of the landing set, when the set ends or drops their
    zone (cmd_set); held records too. A folder that is a jj workspace of the team has its @ read, which snapshots an
    unsaved edit into it.

    Committed-ancestry rule: once the keys are dropped, the request's committed work holds no partner commit, so a
    plain join never carries another zone's work (SPEC v5.5 §17 step 2: each commit holds only its own change). For a
    record with merge_parents, the request is `(<bound>)..@-`, bound being merge_parents' first entry's current
    commit (the zone side, current_commits: a rewrite may have hidden the recorded one) and partner_bound, read before
    any key is dropped. When the request or @ is already conflicted, nothing is moved
    (no merge abandoned, no rebase) and the record keeps v55_set, with one line naming the work order and its folder.
    Otherwise its empty partner merges are abandoned (drop_partner_merges); its first commit goes onto the zone side
    (`rebase -s`) when its parents are not just the zone side, and each later commit made on a partner merge onto its
    other parents (unmerge_fixes); @ moves with them as a descendant. When that leaves a commit of the request, or @
    with edits on top, conflicted, every commit is rebased back onto its original parents (@ with them), which gives
    back each tree, and the record keeps v55_set, with the one line; so too, with no first commit rebased, when the
    request has more than one first commit. An abandoned empty merge holds no change, so it needs no rollback.

    Then, on a partner merge (more than one parent) @ goes onto its first parent, the request's own side
    (wo_cut_folder and set_join put it first): an empty @ is replaced by a new change there, and an @ holding edits is
    rebased there with them (a record kept above for its committed work leaves @ where it is). Edits that conflict
    off the partner merge are never discarded: @ is rebased back onto its original parents, which gives back its
    tree, and the record keeps v55_set, with one line naming the work order and its folder (the set itself may
    already be gone). Otherwise the record loses v55_set, partners and merge_parents and is saved, with one line; a
    folder that is gone only has its record's keys dropped. A jj
    failure, a commit whose change has no visible commit, or more than one (current_commits), or a commit or @ still
    conflicted after the rebase back, exits 1 (jj_failures)."""
    records = [rec for rec in records if rec.get("v55_set") == name]
    if not records:
        return
    cfg = host.jj_config(team)
    with host.jj_failures(f"set {name}"):
        for rec in records:
            tree = host.Path(rec["tree"])
            if host.jj_workspace_of(team, tree) and (stays := _stays(tree, rec, cfg)):
                print(f"set {name}: {rec['wo']} stays stamped with set {name}: its {stays}")
                continue
            for key in ("v55_set", "partners", "merge_parents"):
                rec.pop(key, None)
            team.save_wo(rec)
            print(f"set {name}: {rec['wo']} taken out of the set")


def _stays(tree: Path, rec: dict, cfg) -> str | None:
    """Why the record keeps the set: its work (the request, when it has merge_parents, and @) was already conflicted,
    so nothing is moved, or it conflicts off the partner merge; None when it moved off cleanly."""
    bound = [*host.current_commits(tree, rec["merge_parents"][:1], cfg), *host.partner_bound(tree, rec, cfg)] \
        if rec.get("merge_parents") else []
    if _conflicted(tree, f"(({'|'.join(bound)})..@-) | @" if bound else "@", cfg):
        return f"work in {tree} is already conflicted; resolve it, then join"
    if bound and (committed := _off_partners(tree, bound, cfg)):
        return committed
    if _onto_own_side(tree, cfg):
        return None
    return f"uncommitted edits in {tree} conflict off the partner merge; commit them, then join"


def _conflicted(tree: Path, revs: str, cfg) -> bool:
    """True when any commit in the revset revs is conflicted."""
    jj = host.codeteam_jj
    return bool(jj._log(tree, f"({revs}) & conflicts()", jj._LIST_COMMITS, cfg, None).split())


def _off_partners(tree: Path, bound: list[str], cfg) -> str | None:
    """Rebase the request's committed work, @ with it, off the partner commits (the committed-ancestry rule); None when
    it is off them or nothing is committed, else why the record keeps the set. bound: merge_parents' first entry's
    current commit, then partner_bound."""
    jj, base = host.codeteam_jj, bound[0]
    request = f"({'|'.join(bound)})..@-"
    host.drop_partner_merges(tree, bound, cfg)
    roots = host.request_roots(tree, bound, cfg)
    if not roots:
        return None
    if len(roots) > 1:
        return (f"committed work in {tree} has {len(roots)} first commits ({', '.join(roots)}); make it one line "
                "of commits on the merge, then join")
    # Oldest first: jj log lists children before their parents.
    lineage = [line.split() for line in reversed(jj._log(tree, request, _LINEAGE, cfg, None).splitlines())]
    root = host.current_commits(tree, roots[:1], cfg)[0]
    if jj._log(tree, f"parents({root})", jj._LIST_COMMITS, cfg, None).split() != [base]:
        jj._jj(["rebase", "-s", root, "-o", base], tree, cfg, None)
    host.unmerge_fixes(tree, bound, f"change_id({lineage[0][1]})", cfg)
    # @ moves with the request as its descendant, so edits on it that conflict there roll everything back too.
    work = f"({request}) | @"
    if not _conflicted(tree, work, cfg):
        return None
    _roll_back(tree, lineage, cfg)
    if _conflicted(tree, work, cfg):
        raise jj.JjError(f"{tree}: the request is still conflicted after its rebase back onto the partner merge")
    return f"committed work in {tree}, or edits on it, conflict off the partner merge; commit or resolve, then join"


def _roll_back(tree: Path, lineage: list[list[str]], cfg) -> None:
    """Rebase each commit of lineage ([commit, change, *parents], oldest first) back onto its parents as they were:
    rebasing onto the same parents cancels the conflict terms, so each holds its original tree again. A parent of the
    request is named by its change ID, since rolling it back gave it a new commit ID, and any other parent by its
    current commit (current_commits), so a parent a rewrite hid is not revived; jj skips a commit already in place. No
    op log undo: the repo's newest operation may be another folder's or zone's."""
    changes = {commit: change for commit, change, *_ in lineage}
    for _commit, change, *parents in lineage:
        outside = iter(host.current_commits(tree, [p for p in parents if p not in changes], cfg))
        onto = [f"change_id({changes[p]})" if p in changes else next(outside) for p in parents]
        host.codeteam_jj._jj(["rebase", "-s", f"change_id({change})", *(arg for p in onto for arg in ("-o", p))],
                             tree, cfg, None)


def _onto_own_side(tree: Path, cfg) -> bool:
    """Put the folder's @ on its first parent when it is a partner merge; False when its edits conflict there, with
    @ rebased back onto all its parents (each by its current commit, current_commits). A rebase back that still
    leaves @ conflicted raises JjError."""
    jj = host.codeteam_jj
    state, *parents = jj._log(tree, "@", _AT, cfg, None).split()
    if len(parents) < 2:
        return True
    parents = host.current_commits(tree, parents, cfg)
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
