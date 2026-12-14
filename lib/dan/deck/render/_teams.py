"""The snapshot's teams, kept to the team filter when one is set."""


def _teams(snap, team_filter):
    return [t for t in snap.get("teams") or [] if team_filter in (None, t.get("name"))]
