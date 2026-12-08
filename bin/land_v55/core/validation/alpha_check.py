# alpha_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def alpha_check(team: Team, a: dict, h: str) -> dict:
    """Migrate's check uses the validation tier but appends only its own results.jsonl row.

    The check moves the clone, so it waits for a running validation's validate_lock: the clone stays on that run's
    commit until the run ends."""
    with validate_lock(team):
        res = check_at(team, a, h, "validation")
    with (team.dir / "results.jsonl").open("a") as file:
        file.write(json.dumps(res) + "\n")
    return res
