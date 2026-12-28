from __future__ import annotations

from dan.landing.folders.guards import require_seat
from dan.landing.publication.heads_publish import publish_heads
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_heads_push(ports: LandingPorts, team: Team, a) -> None:
    """heads-push: push the last published commit to heads_remote again and read it back."""
    require_seat(ports, team, "heads-push")
    if team.m.get("heads_remote") in (None, "", "none"):
        die(ports, "heads-push: the manifest sets no heads_remote")
    rows = published_rows(ports, team)
    if not rows:
        die(ports, "heads-push: nothing is published yet")
    code = publish_heads(ports, team, rows[-1]["commit"])
    if code:
        raise SystemExit(code)
