from collections.abc import Iterable


def _name(entry: dict | str) -> str:
    if isinstance(entry, str):
        return entry
    if "unplaced" in entry:
        return f"{', '.join(entry['unplaced']) or entry['step']} (not compared on the base)"
    if entry.get("outcome") == "HUNG" and not entry["tests"] and entry["check"] is None:
        return f"{entry['step']} (timed out)"
    return ", ".join(entry["tests"]) or entry["check"] or entry["step"]


def failure_names(entries: Iterable[dict | str]) -> str:
    """G7 failures named for a message, joined with "; ": a test failure by its tests, else its check, else its step;
    one not placed on the base as "(not compared on the base)", and a whole step that timed out as "(timed out)"."""
    return "; ".join(_name(entry) for entry in entries)
