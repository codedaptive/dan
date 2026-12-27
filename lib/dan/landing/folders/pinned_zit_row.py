from dan.landing.folders.g4_pass_stands import g4_pass_stands
from dan.landing.shared.commands import git
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def pinned_zit_row(ports: LandingPorts, team: LandingTeam, zone: str, tip: str) -> dict | None:
    row = g4_pass_stands(ports, team, zone, tip)
    if row is None or ("with" in row and not (row.get("tip") == tip and _partners_pinned(ports, team, row["with"]))):
        return None
    return row


def _partners_pinned(ports: LandingPorts, team: LandingTeam, recorded: object) -> bool:
    if not isinstance(recorded, dict) or not recorded or not all(recorded.values()):
        return False
    refs = [ref for partner, tip in recorded.items()
            for ref in (f"zone/{partner}^{{tree}}", f"{tip}^{{commit}}^{{tree}}")]
    try:
        current = git(ports, team.repo, "rev-parse", "--revs-only", "--end-of-options", *refs, check=False)
    except (OSError, ProcessError):
        return False
    trees = current.stdout.splitlines()
    return not current.returncode and len(trees) == len(refs) and trees[::2] == trees[1::2]
