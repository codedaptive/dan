from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def restamp_set_member(team: Team, rec: dict, cfg: Path) -> bool:
    """Give a request's record the set keys (set_member_keys) of the landing set that lists it, when its record lacks
    them or names another set or other partners (SPEC v5.5 §17): a request cut before its set was named, or one whose
    set has gained or lost a member since. Return whether the record changed.

    merge_parents keeps the commits the folder sits on where they are known: first the record's own first entry, else
    the cut's zone commit (base); then, per partner in set order, the record's commit for that partner, else the
    partner zone's newest. The folder's sparse set gains the partners' paths when the folder exists. The folder is
    never rebased or moved (§9 step 4: a working folder reaches the new origin when its lead joins); the member's next
    join (set_join) puts it on the partner merge."""
    landing_set = host.zone_set(team, rec["zone"])
    if landing_set is None or {"zone": rec["zone"], "wo": rec["wo"]} not in landing_set["members"]:
        return False
    if (rec.get("v55_set") == landing_set["name"] and rec.get("partners") == landing_set["partners"]
            and rec.get("merge_parents")):
        return False
    keys = host.set_member_keys(team, landing_set, host.Path(rec["zone_folder"]), rec, cfg)
    known = dict(zip(rec.get("partners", []), rec.get("merge_parents", [])[1:]))
    newest = dict(zip(landing_set["partners"], keys["merge_parents"][1:]))
    first = rec["merge_parents"][0] if rec.get("merge_parents") else rec["base"]
    keys["merge_parents"] = [first, *(known.get(partner, newest[partner]) for partner in landing_set["partners"])]
    if host.Path(rec["tree"]).exists():
        host.codeteam_jj.widen_folder(rec["tree"], keys["paths"], config=cfg)
    rec.update(keys)
    team.save_wo(rec)
    return True
