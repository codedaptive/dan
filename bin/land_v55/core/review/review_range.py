# review_range: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def review_range(team: Team, tip: str, seen: list[str]) -> list[str]:
    return out(team.repo, "rev-list", "--no-merges", tip, "--not", *landed_refs(team, team.repo), *seen).splitlines()
