# guard_ledger: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def guard_ledger(team: Team) -> str | None:
    guard = team.c("kong", team.m.get("guard", "Kong"))
    return team.c("guard_ledger", None) or next(
        (str(d) for d in (team.root / "exchange" / guard / "ledger", team.root / "design" / guard / "ledger") if d.exists()), None)
