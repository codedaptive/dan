"""The deck's error log: one timestamped line appended per error."""
from dan.timefmt.stamp import Stamp, stamp


def log_error(ports, text):
    """Append an error to the deck's log: $CODETEAM_DECK_LOG (a leading ~ is the user's home), else
    ~/Library/Logs/codeteam-deck.log."""
    path = ports.expand(ports.environ.get("CODETEAM_DECK_LOG")
                or ports.home / "Library" / "Logs" / "codeteam-deck.log")
    try:
        ports.files.ensure_folder(path.parent)
        now = stamp(ports.clock.now(), Stamp.NAIVE)
        ports.files.append(path, f"{now} {text}\n")
    except OSError:
        pass
