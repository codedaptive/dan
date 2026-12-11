# set_aside_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def set_aside_entry(team: Team, p: Path, reason: str) -> bool:
    """Try to move an entry to queue-stale and log a "set aside" row with the reason; return False if the
    filesystem operation fails. The wos are read before the move, since the entry may be unreadable."""
    try:
        wos = json.loads(p.read_text())["wos"]
    except (OSError, ValueError, KeyError, TypeError):
        wos = ["(unreadable entry)"]
    try:
        stale = team.dir / "queue-stale"
        stale.mkdir(exist_ok=True)
        p.rename(stale / p.name)
    except OSError:
        return False
    team.log({"time": now(), "wos": wos, "result": "set aside", "reason": reason})
    return True
