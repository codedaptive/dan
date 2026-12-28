"""The patrol's LANDING REFUSED line, from land's queue-run.log read directly: land has no landing interface for it."""
from pathlib import Path

REFUSAL_FRESH_MIN = 60


def queue_refusals(files, land_dir: str | Path, now: float, fresh_min: float = REFUSAL_FRESH_MIN) -> list[str]:
    """["LANDING REFUSED: <line>"] for the queue's stop line in land_dir/queue-run.log: its last one while
    land_dir/v55-stopped.json exists, else only a last non-blank line written less than fresh_min minutes ago."""
    log = Path(land_dir, "queue-run.log")
    try:
        stopped = files.exists(Path(land_dir, "v55-stopped.json"))
        if not stopped and now - files.info(log).mtime >= fresh_min * 60:
            return []
        lines = [x.strip() for x in files.read_text(log, errors="replace").splitlines() if x.strip()]
    except OSError:
        return []
    considered = lines if stopped else lines[-1:]
    line = next((x for x in reversed(considered) if "landing queue stopped" in x), None)
    return [f"LANDING REFUSED: {line}"] if line else []
