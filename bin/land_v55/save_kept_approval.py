from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_kept_approval(team: Team, zone: str, change_id: str, current: str, kept: tuple[str, str], approved: str, *,
                       moved: bool = False) -> None:
    """Re-record the approval of the zone's squash out at current that kept_approval kept as (how, since): save it with
    how and the approved commit, then print the re-record line, which names the squash by change_id, marked moved for
    a zone move's squash."""
    how, since = kept
    host.save_approval(team, zone, current, how, approved)
    print(f"re-recorded {change_id} {current} ({'moved, ' if moved else ''}"
          f"{'no change' if how == 're-record' else 'only the recorded fix'} since {since})")
