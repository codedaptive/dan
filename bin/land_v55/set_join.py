from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def set_join(team: Team, rec: dict, cfg: Path) -> dict:
    """Join a landing set member's request onto its zone (SPEC v5.5 §17 step 3), under the zone's ZIT lock, and return
    the conflicts ({commit: paths}; {} when joined). The request's commits from its first one on (the one root of
    `(<merge_parents>)..@-`) are rebased onto the zone with `jj rebase -s`, which carries that commit's descendants
    and leaves the partners' commits where they are; -b would carry the partners' commits onto the zone too.
    Conflicted: the zone bookmark stays, and merge_parents' first entry becomes the zone commit the request
    now sits on, so the next join finds the same first commit. Clean: the zone bookmark moves to the request's last
    commit and the folder goes on a new merge of the zone with each partner zone's newest commit, where G1 runs again;
    merge_parents (those commits) and "joined" are recorded."""
    tree, bookmark = rec["tree"], rec["bookmark"]
    with host.jj_failures(f"join {rec['wo']}"), host.codeteam_jj.zit_lock(team.repo, bookmark):
        first = host.codeteam_jj._log(tree, f"roots(({'|'.join(rec['merge_parents'])})..@-)",
                                      host.codeteam_jj._LIST_COMMITS, cfg, None).split()
        if len(first) != 1:
            host.die(f"join {rec['wo']}: nothing to join; commit the request's work (jj commit) first" if not first
                     else f"join {rec['wo']}: the request has {len(first)} first commits ({', '.join(first)}); "
                          "make its work one line of commits on the merge")
        host.codeteam_jj._jj(["rebase", "-s", first[0], "-o", bookmark], tree, cfg, None)
        scan = host.codeteam_jj._log(tree, f"{bookmark}..@-", 'if(conflict, commit_id ++ "\\n")', cfg, None)
        conflicts = {commit: host.codeteam_jj._conflicted_paths(tree, commit, cfg, None) for commit in scan.split()}
        if conflicts:
            rec["merge_parents"] = [host.codeteam_jj._log(tree, bookmark, "commit_id", cfg, None),
                                    *rec["merge_parents"][1:]]
        else:
            host.codeteam_jj._jj(["bookmark", "move", bookmark, "--to", "@-"], tree, cfg, None)
            # Read before the new merge is made from them, so a partner zone that moves meanwhile changes neither.
            rec["merge_parents"] = [host.codeteam_jj._log(tree, revision, "commit_id", cfg, None)
                                    for revision in (bookmark, *(f"zone/{p}" for p in rec["partners"]))]
            host.codeteam_jj._jj(["new", *rec["merge_parents"]], tree, cfg, None)
            rec["joined"] = host.now()
    team.save_wo(rec)
    return conflicts
