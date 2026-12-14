from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def release_set_folders(team: Team, name: str, records: list[dict]) -> list[dict]:
    """Take the request records that have partners (request_partners, their cut's --with) off them when their zone
    leaves the landing set NAME (cmd_set), held records too (SPEC v5.5 §17 step 8). Each such folder is released
    (codeteam_jj.release_folder); released, or not on its partners, the record loses partners, v55_set and
    merge_parents and is saved, with one line. A released folder's base and zone_boundary follow its new Wuji
    base when available. A record whose folder is gone has nothing to release: it only loses
    those keys. A release ccwuji refuses with exit 3 (it conflicts) leaves the record as it is, its folder on its
    partners, named on one line; any other refusal raises. A record with no partners is not touched. Returns the
    records whose release conflicted."""
    conflicted = []
    for rec in records:
        if not host.request_partners(team, rec["zone"], rec["wo"]):
            continue
        try:
            if host.Path(rec["tree"]).is_dir():
                host.codeteam_jj.release_folder(rec["tree"])
                if base := host.wuji_base(rec["tree"]):
                    rec["base"] = rec["zone_boundary"] = base
        except host.codeteam_jj.JjError as ex:
            if (getattr(ex, "answer", None) or {}).get("exit") != 3:
                raise
            print(f"set {name}: {rec['wo']} keeps its partners: its release conflicts in {rec['tree']}")
            conflicted.append(rec)
            continue
        for key in ("partners", "v55_set", "merge_parents"):
            rec.pop(key, None)
        team.save_wo(rec)
        print(f"set {name}: {rec['wo']} taken out of the set")
    return conflicted
