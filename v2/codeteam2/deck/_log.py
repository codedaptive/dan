"""The deck's error log: one timestamped line appended per error."""
import datetime as dt
import os
from pathlib import Path


def _log(text):
    """Append an error to the deck's log: $CODETEAM_DECK_LOG, else ~/Library/Logs/codeteam-deck.log."""
    path = Path(os.environ.get("CODETEAM_DECK_LOG") or Path.home() / "Library" / "Logs" / "codeteam-deck.log")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {text}\n")
    except OSError:
        pass
