# finding_work_orders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def finding_work_orders(team: Team, feature: str, wos: list[str],
                        me: str | None = None) -> tuple[set[str], dict[str, dict]]:
    in_feature = {item["wo"] for item in load_feature(team, feature)["landed"]}
    in_feature.update(wo for wo in wos if (rec := landed_rec(team, wo)) and feature_of(rec) == feature)
    rows = review_records(team)
    pending = {wo: row for wo, row in rows.items() if row["state"] == "pending" and row.get("feature", wo) == feature}
    if me:
        # A --with set lands in one step, and its Stage 3 request has the set's commits read together. While the filer
        # still owes a verdict on one member, a finding may name any member, and that verdict sends the whole set
        # back (D390, Orc-Moot #4078: Kong found GLK's classifier wrong, finding refused it, and the set landed).
        for path in entries(team):
            members = json.loads(path.read_text())["wos"]
            if any(rows.get(m, {}).get("state") == "pending" and rows[m]["reviewers"].get(me) == "pending"
                   for m in members):
                pending.update({m: rows[m] for m in members if m in rows and rows[m].get("feature", m) == feature})
    return in_feature | pending.keys(), pending
