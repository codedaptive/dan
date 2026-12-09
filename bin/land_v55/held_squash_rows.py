"""held_squash_rows: queue's lines for the v5.5 squashes held out of a batch."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def held_squash_rows(team: Team) -> list[str]:
    """One line per hold in HOLDS_FILE whose zone still has a folder and whose squash out (zone_squash) is still the
    held change, `<change_id>  <zone>  HELD  waits: held by <by> <MM-DD HH:MM>: <because>`, in the file's order; a hold
    whose zone the library cannot answer for is shown anyway. [] for a team not on [land] v55."""
    holds = host.squash_holds(team)
    if not holds or not team.v55:
        return []
    cfg = host.jj_config(team)
    return [f"{change_id}  {hold['zone']}  HELD  waits: held by {hold['by']} {host.hold_stamp(hold['at'])}: "
            f"{hold['because']}" for change_id, hold in holds.items() if _still_out(team, hold["zone"], change_id, cfg)]


def _still_out(team: Team, zone: str, change_id: str, cfg: Path) -> bool:
    if not (team.root / "zwt" / zone).is_dir():
        return False
    try:
        return host.zone_squash(team, zone, cfg) == change_id
    except host.codeteam_jj.JjError:
        return True
