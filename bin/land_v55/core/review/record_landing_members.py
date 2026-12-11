# record_landing_members: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def record_landing_members(team: Team, entry: dict, old: str, recs: dict[str, dict],
                           commits: list[tuple[str, str]], recheck: bool) -> list[dict]:
    rows = []
    tips = dict(entry_members(entry))
    whole = [wo for wo, _ in entry_members(entry)]
    for wo, commit in commits:
        rec = recs[wo]
        git(team.repo, "update-ref", f"refs/landed/{wo}", tips[wo])
        rec["stage2"] = keep_stage2_records(team.dir, wo, rec.get("stage2", []))     # before cleanup removes the tree
        cleanup_landing(team, rec, tips[wo])
        rec["landed_commit"] = commit
        row = {"time": now(), "wos": [wo], "zone": rec["zone"], "hash": commit, "range": f"{old}..{commit}",
               "base": entry["base"], "zones": entry["zones"], "recheck": recheck, "review": "before", "stage2": rec.get("stage2", []),
               "feature": feature_of(rec), "fixes": rec.get("fixes") or []}
        if len(whole) > 1:
            row["set"] = whole              # only the set's last commit holds all of it (D368)
        if rec.get("no_build"):
            row["no_build"] = rec["no_build"]   # 'comment-only: no build, no tests' (D412)
        rec["landed_base"] = entry["base"]
        rec["landed_at"] = row["time"]
        team.save_wo(rec)
        team.wo_file(wo).rename(team.wo_file(wo).with_suffix(".landed.json"))
        team.log(row)
        rows.append(row)
        old = commit
        print(f"landed {wo} at {commit[:10]}" + (f" ({row['no_build']})" if row.get("no_build") else ""))
    return rows
