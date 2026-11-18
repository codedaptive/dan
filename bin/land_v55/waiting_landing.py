from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def waiting_landing(team: Team) -> list[str]:
    """The change IDs that wait for a verdict in LANDING_FILE (landing_members: the one landing, or a batch's members
    in approval order), [] when no landing waits."""
    path = team.dir / host.LANDING_FILE
    if not path.is_file():
        return []
    return [member["change_id"] for member in host.landing_members(host.json.loads(path.read_text()))]
