from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def set_join(team: Team, rec: dict, cfg: Path) -> JoinResult:
    """Join a landing set member's request onto its zone (SPEC v5.5 §5 steps 2-3, §17 step 3), under the zone's ZIT
    lock. The zone bookmark moves only once G1 has passed on the request merged with each partner's side: the last
    commit of the partner's open set-member request folder (partner_folder_tip, §17 step 2) when there is one, else
    the partner zone's newest commit.

    The request is the commits of `(<merge_parents' first entry> | <partner_bound>)..@-`, the first being its one
    root: a partner's side is a parent of the request's merge, never one of its own commits (§17 step 2: each of the
    lead's commits holds only its own change), so a partner commit jj rewrote after the merge is not read as the
    request's. Each empty request commit with a partner commit among its parents (such as a partner merge the lead
    committed, holding no change of its own) is abandoned first. Each commit made on a partner merge (a fix after a
    failing G1, or ccjin's receipts) is rebased onto its parents without the partner commits, the first commit only
    when it holds nothing outside validation/jin/; when the first commit then does not sit on the zone's current
    commit, shared's join rebases the request from it onto the zone (`-s`, so no partner commit is carried). Returns
    a JoinResult:
    - "conflicted": a commit of the request on the zone is conflicted ({commit: paths}), whether a rebase here left
      it or an earlier one did; merge_parents' first entry becomes the zone commit, so the next join finds the same
      first commit.
    - "moved": a fix was rebased (a rebased commit, or one on it, changing a path outside validation/jin/), or the
      request was (its first commit, once off the merge, not on the zone's current commit), or the folder is not on
      a merge of the request's last commit with each partner's side (a partner side that moved since counts as not;
      partner sides on one commit count once, as they are one parent of the merge; a folder whose rebased commits
      hold only receipts counts as on it when each such commit sat on each partner's side); the folder goes on that
      merge, where G1 runs, and the bookmark stays. A partner's side that
      differs from the one G1 last ran with (its merge_parents entry) in a path of the member zone's scope also
      makes it "moved", even when @'s parents already name it (jj rebased @ onto a rewritten partner commit); a
      partner move with nothing in that scope does not.
    - "joined": the folder was on that merge with nothing new, so G1 passed there; the bookmark moves to the request's
      last commit and the folder goes on a new merge of the zone with each partner's side; "joined" is
      recorded, and cmd_join then removes the folder.
    merge_parents is [the zone commit, those partner sides] after every outcome, and zone_boundary the zone commit
    read under the lock, or the boundary already recorded where zone_boundary.py keeps it.
    Under Mortar history it exits 2 (CONFLICT) before any jj call: landing sets wait for Mortar G6/G7."""
    if host.codeteam_jj.history() == "mr":
        host.die(f"join {rec['wo']}: in landing set {rec['v55_set']}: landing sets wait for Mortar G6/G7",
                 host.CONFLICT)
    jj, tree, bookmark, partners = host.codeteam_jj, rec["tree"], rec["bookmark"], rec["merge_parents"][1:]
    with host.jj_failures(f"join {rec['wo']}"), jj.zit_lock(team.repo, bookmark):
        bound = [rec["merge_parents"][0], *host.partner_bound(tree, rec, cfg)]
        _drop_partner_merges(tree, bound, cfg)
        first = _first(tree, rec, bound, cfg)
        fixed, sides = _unmerge_fixes(tree, bound, first, cfg)
        # A receipts-only first commit rebased off the merge has a new commit id.
        first = _first(tree, rec, bound, cfg)
        zone = jj._log(tree, bookmark, "commit_id", cfg, None)
        rec["zone_boundary"] = host.zone_boundary(rec, zone, cfg)
        rebased = jj._log(tree, f"parents({first})", jj._LIST_COMMITS, cfg, None).split() != [zone]
        if rebased:
            # The ZIT lock is held here and is not re-entrant, so join is told not to take it again.
            conflicts = jj.join(team.repo, tree, "@-", bookmark, config=cfg, lock=lambda _path: host.nullcontext(),
                                source=first).conflicts
        else:
            conflicts = _conflicts(tree, bookmark, cfg)
        if conflicts:
            rec["merge_parents"] = [zone, *partners]
            team.save_wo(rec)
            return jj.JoinResult("conflicted", conflicts)
        last = jj._log(tree, f"heads(({'|'.join([bookmark, *bound[1:]])})..@-)", "commit_id", cfg, None)
        # Each partner's side: the committed work of its open set-member folder (partner_folder_tip) when there is
        # one, else its zone's newest commit. Read once, so the merge G1 is judged on, the new merge and
        # merge_parents name the same partner commits even if a partner folder or zone moves meanwhile.
        newest = [host.partner_folder_tip(team, rec, p, f"{bookmark}..{last}", cfg)
                  or jj._log(tree, f"zone/{p}", "commit_id", cfg, None) for p in rec["partners"]]
        # Sets, not lists: jj gives a merge one parent per distinct commit, so partners on one commit appear once.
        # Receipts rebased off the merge leave @'s parent as `last` alone; they were on the merge when each sat on
        # newest.
        on_merge = set(jj._log(tree, "@-", jj._LIST_COMMITS, cfg, None).split()) == (
            {last} if sides else {last, *newest}) and all(side == set(newest) for side in sides)
        status = "moved" if fixed or rebased or _moved_in_reach(team, rec, partners, newest, cfg) \
            or not on_merge else "joined"
        if status == "joined":
            jj._jj(["bookmark", "move", bookmark, "--to", last], tree, cfg, None)
            rec["joined"] = host.now()
        rec["merge_parents"] = [last if status == "joined" else zone, *newest]
        # jj abandons the empty working-copy commit it leaves, so these never pile up.
        jj._jj(["new", last, *newest], tree, cfg, None)
    team.save_wo(rec)
    return jj.JoinResult(status, {})


def _first(tree: Path, rec: dict, bound: list, cfg: Path) -> str:
    """The request's first commit, the one root of `(<bound>)..@-`; dies when there is none or more than one."""
    first = host.codeteam_jj._log(tree, f"roots(({'|'.join(bound)})..@-)",
                                  host.codeteam_jj._LIST_COMMITS, cfg, None).split()
    if len(first) != 1:
        host.die(f"join {rec['wo']}: nothing to join; commit the request's work (jj commit) first" if not first
                 else f"join {rec['wo']}: the request has {len(first)} first commits ({', '.join(first)}); "
                      "make its work one line of commits on the merge")
    return first[0]


def _drop_partner_merges(tree: Path, bound: list, cfg: Path) -> None:
    """Abandon each empty request commit with a partner commit among its parents: a commit of an empty partner
    merge (a merge the lead committed). It holds no change of its own (its tree is its parents' merge), so
    abandoning it leaves every tree as it was; jj rebases its descendants, @ among them, onto its parents."""
    revset = f"(({'|'.join(bound)})..@-) & children({'|'.join(bound[1:])}) & empty()"
    host.codeteam_jj._jj(["abandon", revset], tree, cfg, None)


def _moved_in_reach(team: Team, rec: dict, recorded: list, newest: list, cfg: Path) -> bool:
    """True when a partner's side (newest: a partner folder's last commit or its zone's newest) differs from the commit G1 last ran with (recorded, merge_parents'
    partner entries in rec["partners"]' order) in a path an entry of the member zone's scope holds (SPEC v5.5 §17
    step 3). jj reads a recorded commit by its id even after a rewrite hid it. A zone with no owns entry (orc, which
    v55_zones adds) is scoped to the whole tree ("."), as api_delta reads it. Each changed file gives its source and
    its path, since `diff --name-only` prints only a rename's target and a file moved out of the scope would pass."""
    scope = team.zones.get(rec["zone"], ["."])
    for was, now in zip(recorded, newest):
        if was == now:
            continue
        paths = host.codeteam_jj._jj(["diff", "--from", was, "--to", now, "-T",
                                      'source.path() ++ "\\n" ++ target.path() ++ "\\n"'], rec["tree"], cfg,
                                     None).stdout.splitlines()
        if any(host.in_scope(path, entry) for path in paths for entry in scope):
            return True
    return False


def _unmerge_fixes(tree: Path, bound: list, first: str, cfg: Path) -> tuple[bool, list]:
    """Rebase each request commit that has a partner commit (bound[1:]: partner_bound) among its parents onto its
    other parents, oldest first, so the request is one line. The first commit stays on its merge when it changes a
    path outside validation/jin/ (shared's join then rebases the request from it); a receipts-only first is rebased
    like the rest. Returns whether any fix was rebased (a rebased commit, the root or its descendants up to @-,
    changing a path outside validation/jin/) and the partner parents each rebased root had (one set per root)."""
    jj, partners = host.codeteam_jj, "|".join(bound[1:])
    revset = f"roots((({'|'.join(bound)})..@-) & children({partners}) ~ ({first} & files(~{host.RECEIPTS})))"
    fixed, sides = False, []
    # Rebasing one root rewrites its descendants, so the next one is looked up again rather than taken from a list.
    while root := jj._log(tree, revset, jj._LIST_COMMITS, cfg, None).split():
        fixed = fixed or bool(jj._log(tree, f"({root[0]}::@-) & files(~{host.RECEIPTS})", jj._LIST_COMMITS, cfg,
                                      None).split())
        sides.append(set(jj._log(tree, f"parents({root[0]}) & ({partners})", jj._LIST_COMMITS, cfg, None).split()))
        onto = jj._log(tree, f"parents({root[0]}) ~ ({partners})", jj._LIST_COMMITS, cfg, None).split()
        jj._jj(["rebase", "-s", root[0], *(arg for parent in onto for arg in ("-o", parent))], tree, cfg, None)
    return fixed, sides


def _conflicts(tree: Path, bookmark: str, cfg: Path) -> dict:
    """Each conflicted commit of `<bookmark>..@-` with its conflicted paths."""
    scan = host.codeteam_jj._log(tree, f"{bookmark}..@-", 'if(conflict, commit_id ++ "\\n")', cfg, None)
    return {commit: host.codeteam_jj._conflicted_paths(tree, commit, cfg, None) for commit in scan.split()}
