from argparse import Namespace

from dan.landing.findings.squash import file_squash_fix_forwards
from dan.landing.positions.landed_squash import landed_squash
from dan.landing.review.publications import published_change
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def cmd_file_fix_forwards(ports: LandingPorts, team: LandingTeam, a: Namespace) -> None:
    """Resolve all named publications before filing any squash's FIX-FORWARD lines."""
    resolved = []
    for name in a.changes:
        row = published_change(ports, team, name)
        if row is None:
            die(ports, f"file-fix-forwards: {name} is not a published change", code=1)
        landed = row.get("landed", row["commit"])
        rec = landed_squash(ports, team.repo, landed)
        if rec is None:
            die(ports, f"file-fix-forwards: {name}: {landed} is not a landed squash", code=1)
        resolved.append((rec, row))
    for rec, row in resolved:
        file_squash_fix_forwards(ports, team, team.repo, rec, row)
        ports.output(f"fix-forwards filed for {row['change_id']} from {rec['commit']}")
