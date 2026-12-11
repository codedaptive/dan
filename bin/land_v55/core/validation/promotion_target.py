# promotion_target: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def promotion_target(team: Team) -> str | None:
    T = move_tip(team)
    rows = stage_rows(team, validation_rows(team), T)
    is_ancestor = ancestry(team)
    findings, landed, inner = list(all_findings(team)), landed_hashes(team), set_inner_commits(team)
    return next((row["commit"] for row in reversed(rows)
                 if row["commit"] not in inner and (T is None or row["commit"] == T or is_ancestor(T, row["commit"]))
                 and stage6_passed(rows, row["commit"]) and is_ancestor(row["commit"], team.landing)
                 and not unfixed_failures(row["commit"], findings, landed, is_ancestor)), None)
