from dan.landing.shared.commands import git
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def partner_trees_match(ports: LandingPorts, team: LandingTeam, recorded: dict[str, str]) -> bool:
    if not recorded:
        return True
    refs = []
    for partner, tip in recorded.items():
        if not tip:
            return False
        refs.extend((f"zone/{partner}^{{tree}}", f"{tip}^{{commit}}^{{tree}}"))
    try:
        current = git(ports, team.repo, "rev-parse", "--revs-only", "--end-of-options", *refs, check=False)
    except (OSError, ProcessError):
        return False
    trees = current.stdout.splitlines()
    return not current.returncode and len(trees) == len(refs) and trees[::2] == trees[1::2]
