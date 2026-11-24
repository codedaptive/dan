# finding_work_orders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def finding_work_orders(team: Team, feature: str, wos: list[str],
                        me: str | None = None) -> tuple[set[str], dict[str, dict]]:
    in_feature = {item["wo"] for item in load_feature(team, feature)["landed"]}
    in_feature.update(wo for wo in wos if (rec := landed_rec(team, wo)) and feature_of(rec) == feature)
    rows = review_records(team)
    pending = {wo: row for wo, row in rows.items() if row["state"] == "pending" and row.get("feature", wo) == feature}
    if me:
        # A lone work order the filer already passed at its tip, not yet landed: a finding on it is stored and routed
        # at once. A set member is not counted: a late finding on a set the filer owes no verdict in stays refused.
        in_feature.update(wo for wo, row in rows.items() if not row.get("with") and row.get("feature", wo) == feature
                          and recorded_pass(team, row, me))
        # A --with set lands in one step, and its Stage 3 request has the set's commits read together; each member's
        # review row names its partners in "with", so the set is read from the rows, not the queue. While the filer
        # still owes a verdict on one member, a finding may name any partner that row names, and that verdict sends
        # the whole set back (D390, Orc-Moot #4078: Kong found GLK's classifier wrong, finding refused it, and the
        # set landed).
        for row in rows.values():
            if row["state"] == "pending" and row["reviewers"].get(me) == "pending":
                pending.update({o["wo"]: rows[o["wo"]] for o in row.get("with", [])
                                if o["wo"] in rows and rows[o["wo"]].get("feature", o["wo"]) == feature})
    return in_feature | pending.keys(), pending
