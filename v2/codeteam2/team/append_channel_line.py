import datetime as dt
from pathlib import Path


def append_channel_line(path: Path, sender: str, kind: str, to: str, text: str) -> None:
    """Append one line in v1's channel log format (bin/land_v55/session/say/post.py) to `path`, making its folder;
    the text's whitespace runs become single spaces."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M} | {sender} | {kind} {to} | {' '.join(text.split())}\n")
