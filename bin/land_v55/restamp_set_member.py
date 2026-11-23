from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def restamp_set_member(team: Team, rec: dict, cfg: Path) -> bool:
    """Give a request's record the set keys (set_member_keys) of the landing set that lists it, when its record lacks
    them or names another set or other partners (SPEC v5.5 §17): a request cut before its set was named, or one whose
    set has gained a member or lost a partner since. Return whether the record changed.

    merge_parents' first entry is the newest commit in the folder's ancestry that is in the zone's current history or
    the cut's, usually the zone commit the request is based on (a lone join that rebased the request leaves the cut's
    base stale; a publish that rewrote the zone commit under the folder leaves the cut's base the one it sits on), read
    without snapshotting the folder, or the cut's base when the folder is gone. Then, per partner in set order, the
    record's commit for that partner, else the partner zone's newest. The folder's sparse set gains the partners' paths
    when the folder exists. The folder is never rebased or moved (§9 step 4: a working folder reaches the new origin
    when its lead joins); the member's next join (set_join) puts it on the partner merge."""
    landing_set = host.zone_set(team, rec["zone"])
    if landing_set is None or {"zone": rec["zone"], "wo": rec["wo"]} not in landing_set["members"]:
        return False
    if (rec.get("v55_set") == landing_set["name"] and rec.get("partners") == landing_set["partners"]
            and rec.get("merge_parents")):
        return False
    keys = host.set_member_keys(team, landing_set, host.Path(rec["zone_folder"]), rec, cfg)
    known = dict(zip(rec.get("partners", []), rec.get("merge_parents", [])[1:]))
    newest = dict(zip(landing_set["partners"], keys["merge_parents"][1:]))
    first = rec["base"]
    if host.Path(rec["tree"]).exists():
        first = host.codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r",
                                      f"heads(::@ & (::{rec['bookmark']} | ::{rec['base']}))", "-T", "commit_id"],
                                     rec["tree"], cfg, None).stdout
        host.codeteam_jj.widen_folder(rec["tree"], keys["paths"], config=cfg)
    keys["merge_parents"] = [first, *(known.get(partner, newest[partner]) for partner in landing_set["partners"])]
    rec.update(keys)
    team.save_wo(rec)
    return True
