# promoted_notices: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def promoted_notices(team: Team, old: str, new: str) -> None:
    files = out(team.repo, "diff", "--name-only", old, new).splitlines()
    is_ancestor = ancestry(team)
    wos = [wo for row in read_landing_rows(team) if row.get("hash") and is_ancestor(row["hash"], new)
           and not is_ancestor(row["hash"], old) for wo in row.get("wos", [])]
    for to, zones in promotion_coordinators(team, files).items():
        team.notify(to, "NOTE", f"Promoted {new} ({', '.join(wos) or 'no recorded work orders'}) to base and integration; "
                    f"changes your zones: {', '.join(zones)}; merge integration at your next stopping point.")
    msg = f"{team.m.get('base', 'main')} promoted to {new[:10]} (Stage 6 passed at {new[:10]})."
    team.notify(team.c("orchestrator", "orc"), "PUSHED", msg)
    for assistant in team.m.get("assistants") or []:
        if (assistant.get("role") or assistant.get("name") or "").lower() == "backporter":
            team.notify(assistant.get("name"), "PUSHED", msg + " Ship it: your EE checks on the new tip, then push it to GitHub.")
