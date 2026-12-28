"""The patrol's LANDING REFUSED line, from land's queue-run.log read directly: land has no landing interface for it."""
from pathlib import Path

REFUSAL_FRESH_MIN = 60


def queue_refusals(files, land_dir: str | Path, now: float, fresh_min: float = REFUSAL_FRESH_MIN) -> list[str]:
    """["LANDING REFUSED: <line>"] when land_dir/queue-run.log was written less than fresh_min minutes ago and its
    last non-blank line is a refusal; else []."""
    log = Path(land_dir, "queue-run.log")
    try:
        if now - files.info(log).mtime >= fresh_min * 60:
            return []
        text = files.read_text(log, errors="replace")
    except OSError:
        return []
    line = next((x.strip() for x in reversed(text.splitlines()) if x.strip()), "")
    if any(marker in line for marker in ("landing queue stopped", "prepare failed in")):
        return [f"LANDING REFUSED: {line}"]
    return []
