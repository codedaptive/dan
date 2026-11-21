# alpha_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def alpha_check(team: Team, a: dict, h: str) -> dict:
    """Migrate's check uses the validation tier but appends only its own results.jsonl row."""
    res = check_at(team, a, h, "validation")
    with (team.dir / "results.jsonl").open("a") as file:
        file.write(json.dumps(res) + "\n")
    return res
