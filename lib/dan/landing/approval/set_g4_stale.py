from dan.landing.approval.missing_partners_stale import missing_partners_stale
from dan.landing.folders.membership import zone_set
from dan.landing.folders.partners_at_base import partners_at_base
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.commands import git
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def set_g4_stale(ports: LandingPorts, team: LandingTeam, zone: str) -> bool:
    record = zone_set(ports, team, zone) or retired_zone_set(ports, team, zone)
    if not record or not record["partners"]:
        return False
    partners = record["partners"]
    row = next((r for r in reversed(read_landing_rows(team, ports=ports)) if r.get("zit") == f"zone/{zone}"), {})
    if row.get("passed") is not True:
        return True
    if not row.get("origin"):
        return "with" in row or not partners_at_base(ports, team, partners, row.get("commit"))
    if not isinstance(row.get("with"), dict):
        return True
    if missing_partners_stale(ports, team, row, partners):
        return True
    return _evidence_changed(ports, team, row["origin"], row["with"])


def _evidence_changed(ports: LandingPorts, team: LandingTeam, origin: str, recorded: dict[str, str]) -> bool:
    refs = [team.m.get("base", "main")]
    for partner, tip in recorded.items():
        if not tip:
            return True
        refs.extend((f"zone/{partner}^{{tree}}", f"{tip}^{{commit}}^{{tree}}"))
    try:
        current = git(ports, team.repo, "rev-parse", "--revs-only", "--end-of-options", *refs, check=False)
    except (OSError, ProcessError):
        return True
    resolved = current.stdout.splitlines()
    if current.returncode or len(resolved) != len(refs):
        return True
    return resolved[0] != origin or resolved[1::2] != resolved[2::2]
