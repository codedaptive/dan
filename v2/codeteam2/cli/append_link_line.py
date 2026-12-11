import datetime as dt
from pathlib import Path


def append_link_line(path: Path, sender: str, kind: str, to: str, text: str) -> None:
    """Append v1 post's channel log line (bin/land_v55/session/say/post.py) to a team link's log, without v1's
    delivery: the linked team's own say already delivered the message."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M} | {sender} | {kind} {to} | {' '.join(text.split())}\n")
