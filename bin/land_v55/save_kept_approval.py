from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_kept_approval(team: Team, change_id: str, current: str, kept: tuple[str, str], approved: str, *,
                       moved: bool = False) -> None:
    """Re-record the approval of change_id at current that kept_approval kept as (how, since): save it with how and the
    approved commit, then print the re-record line, marked moved for a zone move's squash."""
    how, since = kept
    host.save_approval(team, change_id, current, how, approved)
    print(f"re-recorded {change_id} {current} ({'moved, ' if moved else ''}"
          f"{'no change' if how == 're-record' else 'only the recorded fix'} since {since})")
