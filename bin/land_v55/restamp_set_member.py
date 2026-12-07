from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def restamp_set_member(team: Team, rec: dict, cfg: Path) -> bool:
    """Give a request's record the set keys (set_member_keys) of the open landing set holding its zone (zone_set, not
    set_published), when its record lacks them or names another set or other partners (SPEC v5.5 §17): a request cut
    before its set was named, or one whose set has gained a member or lost a partner since. Return whether the record
    changed.

    merge_parents' first entry is the newest commit in the folder's ancestry that is in the zone's current history or
    the cut's, usually the zone commit the request is based on (a lone join that rebased the request leaves the cut's
    base stale; a publish that rewrote the zone commit under the folder leaves the cut's base the one it sits on), read
    without snapshotting the folder, or the cut's base when the folder is gone (it is not a jj workspace of team.repo,
    jj_workspace_of: missing, or left with no workspace in it). Then, per partner in set order, the
    record's commit for that partner, else the partner zone's newest (set_member_keys; the next join reads each partner's side again, set_join). Then each departed partner's commit (one the
    record holds for a zone that is no longer a partner) while it is still in the folder's ancestry: the folder sits on
    a merge with it until the next join, and set_join excludes every merge_parents entry after the first, so the
    request's root stays its own commit rather than the departed partner's. The record's paths and, when the folder is
    not gone, its sparse set gain the partners' paths and the files at the zone's and partners' tips that the zone's
    ccjin unit and zone checks cover (covered_check_files), as a set member's cut holds them. The folder is never rebased or moved (§9 step 4: a working folder reaches the new
    origin when its lead joins); the member's next join (set_join) puts it on the merge with the current partners."""
    landing_set = host.zone_set(team, rec["zone"])
    if landing_set is None or host.set_published(team, landing_set):
        return False
    if (rec.get("v55_set") == landing_set["name"] and rec.get("partners") == landing_set["partners"]
            and rec.get("merge_parents")):
        return False
    keys = host.set_member_keys(team, landing_set, host.Path(rec["zone_folder"]), rec, cfg)
    covers = host.covered_check_files(team, rec["zone"], host.Path(rec["zone_folder"]),
                                      [rec["zone"], *landing_set["partners"]])
    keys["paths"] = list(dict.fromkeys([*keys["paths"], *covers]))
    known = dict(zip(rec.get("partners", []), rec.get("merge_parents", [])[1:]))
    newest = dict(zip(landing_set["partners"], keys["merge_parents"][1:]))
    first = rec["base"]
    if host.jj_workspace_of(team, rec["tree"]):
        first = host.codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r",
                                      f"heads(::@ & (::{rec['bookmark']} | ::{rec['base']}))", "-T", "commit_id"],
                                     rec["tree"], cfg, None).stdout
        host.codeteam_jj.widen_folder(rec["tree"], keys["paths"], config=cfg)
    current = [known.get(partner, newest[partner]) for partner in landing_set["partners"]]
    keys["merge_parents"] = [first, *current, *_departed(team, rec, landing_set["partners"], current, cfg)]
    rec.update(keys)
    team.save_wo(rec)
    return True


def _departed(team: Team, rec: dict, partners: list, current: list, cfg: Path) -> list:
    """The record's merge_parents entries for zones no longer among the partners (slots of departed partners, and the
    entries past the record's partner slots), in record order, without the current partners' commits, that are still
    in the folder's ancestry; none when the folder is gone (not a jj workspace of team.repo)."""
    slots = rec.get("partners", [])
    held = rec.get("merge_parents", [])[1:]
    candidates = [commit for partner, commit in zip(slots, held) if partner not in partners] + held[len(slots):]
    candidates = list(dict.fromkeys(commit for commit in candidates if commit not in current))
    if not candidates or not host.jj_workspace_of(team, rec["tree"]):
        return []
    kept = host.codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", f"({'|'.join(candidates)}) & ::@",
                                 "-T", host.codeteam_jj._LIST_COMMITS], rec["tree"], cfg, None).stdout.split()
    return [commit for commit in candidates if commit in kept]
