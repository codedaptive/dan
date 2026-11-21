# set_aside_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def set_aside_entry(team: Team, p: Path) -> bool:
    """Try to move an entry to queue-stale; return False if the filesystem operation fails."""
    try:
        stale = team.dir / "queue-stale"
        stale.mkdir(exist_ok=True)
        p.rename(stale / p.name)
        return True
    except OSError:
        return False
