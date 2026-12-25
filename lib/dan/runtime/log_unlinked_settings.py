from contextlib import suppress
from pathlib import Path

from dan.failures.append_unless_logged import append_unless_logged
from dan.paths.fault_log import fault_log_path
from dan.paths.program_name import program_name


def log_unlinked_settings(ports, home: Path, launch_dir: Path) -> None:
    """Write the fault line for a seat whose settings.json and settings.local.json are both already taken."""
    d = launch_dir / ".claude"
    with suppress(OSError):
        append_unless_logged(
            ports.files,
            ports.clock,
            fault_log_path(home),
            tool=program_name("codeteam"),
            version="5.5",
            reason=f"team settings not linked: {launch_dir.name}",
            folder=f"{d / 'settings.json'} {d / 'settings.local.json'}",
            minutes_lost=0.0,
        )
