"""team_flags: a team's loop state and heartbeat age from its marker files."""
from pathlib import Path


def team_flags(ports, home, now):
    """The team's loop state from its marker files, and the age of its heartbeat (None when unreadable)."""
    home = Path(home)
    v2 = home / "v2"
    if ports.files.exists(home / "HALTED"):
        state = "HALTED"
    elif ports.files.exists(v2 / "up") and not ports.files.exists(v2 / "down"):
        state = "up"
    else:
        state = "down" if ports.files.exists(v2 / "down") else "?"
    try:
        beat = max(0, now - int(ports.files.read_text(v2 / "heartbeat").strip()))
    except (OSError, ValueError):
        beat = None
    return {"state": state, "heartbeat_age_s": beat}
