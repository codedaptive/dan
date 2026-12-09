"""release_squash: lift a v5.5 squash's hold (land-hold CHANGE --release)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def release_squash(team: Team, change: str) -> None:
    """Remove the hold recorded under the change ID change resolves to; exit 2 (`<change> is not held`) when that key
    holds nothing. For an unknown name (unknown_revision) the hold recorded under change itself is removed (an
    abandoned squash's hold can still be released), and with none there change names nothing: `<change> is not
    queued`, exit 5. Any other library fault goes to jj_failures: `land-hold <change>: <error>`, exit 1."""
    cfg = host.jj_config(team)
    holds = host.squash_holds(team)
    with host.jj_failures(f"land-hold {change}"):
        try:
            change_id = host.codeteam_jj.resolve_revision(team.repo, change, config=cfg)[0]
        except host.codeteam_jj.JjError as e:
            if not host.unknown_revision(e):
                raise
            change in holds or host.die(f"{change} is not queued")
            change_id = change
    holds.pop(change_id, None) or host.die(f"{change} is not held", 2)
    host.save_record(team.dir / host.HOLDS_FILE, holds)
    print(f"{change_id}: released")
