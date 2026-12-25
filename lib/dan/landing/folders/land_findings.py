from dan.landing.records.lines import read_rows
from dan.landing.shared.commands import SECURITY_HELD_DIR
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def land_findings(ports: LandingPorts, team: Team, rec: dict, unreadable: str) -> dict:
    """What the land records hold of a request's findings when its folder's own cannot be read, and why they cannot."""
    review_fails, security_held = (
        [row for row in read_rows(ports.files, team.dir / folder / f"{rec['zone']}.jsonl", missing_ok=True)
         if row["wo"] == rec["wo"]]
        for folder in ("reviews", SECURITY_HELD_DIR))
    return {"unreadable": unreadable, "review_fails": review_fails, "security_held": security_held}
