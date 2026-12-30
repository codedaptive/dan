"""The recovery instructions of a seat starting now, naming the earlier handoff its ledger holds."""
from pathlib import Path

from dan.ports.files import Files
from dan.team.team_cold_start_recovery import cold_start_recovery


def seat_recovery(files: Files, team: str, manifest: Path | str, seat: str, session_dir: Path) -> str:
    """The recovery instructions for `seat`, whose ledger is under `session_dir`."""
    from dan.paths.handoff_path import handoff_path

    ledger = session_dir / "ledger"
    previous = handoff_path(ledger, read_exists=files.exists)
    return cold_start_recovery(team, seat, manifest=manifest, next_handoff=handoff_path(ledger),
                               handoff=previous if files.exists(previous) else None)
