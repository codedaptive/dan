# v54_unmoved: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def v54_unmoved(team: Team) -> bool:
    return not team.lab and git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}",
                                check=False).returncode != 0
