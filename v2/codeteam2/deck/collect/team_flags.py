"""team_flags: a team's loop state and heartbeat age from its marker files."""
from pathlib import Path


def team_flags(home, now):
    """The team's loop state from its marker files, and the age of its heartbeat (None when unreadable)."""
    home = Path(home)
    v2 = home / "v2"
    if (home / "HALTED").exists():
        state = "HALTED"
    elif (v2 / "up").exists() and not (v2 / "down").exists():
        state = "up"
    else:
        state = "down" if (v2 / "down").exists() else "?"
    try:
        beat = max(0, now - int((v2 / "heartbeat").read_text().strip()))
    except (OSError, ValueError):
        beat = None
    return {"state": state, "heartbeat_age_s": beat}
