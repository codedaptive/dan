from pathlib import Path

from dan.ports.files import is_file


def seat_settings_files(files, claude: Path, team_claude: Path) -> list[str]:
    """The seat's settings.json when it is a file, and its settings.local.json when that links to the team's."""
    own, local = claude / "settings.json", claude / "settings.local.json"
    found = [str(own)] if is_file(files, own) else []
    if files.is_link(local) and Path(files.link_target(local)) == team_claude / "settings.json":
        found.append(str(local))
    return found
