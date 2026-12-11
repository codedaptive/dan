"""build_commands: the shipped slash commands, each scrubbed."""
from pathlib import Path

from export_agents.export_failed import ExportFailed
from export_agents.scrub_doc import scrub_doc


def build_commands(catalog: Path, ship: list[str], personas: dict[str, str | None]) -> tuple[dict, list[str]]:
    """Returns ({"commands/<c>.md": (text, [catalog source])}, drop notes) for each command in mapping.toml
    [commands].ship. A shipped command the catalog lacks fails the export."""
    files, notes = {}, []
    for command in ship:
        source = f"commands/{command}.md"
        if not (Path(catalog) / source).is_file():
            raise ExportFailed(f"command {command} is in mapping.toml [commands].ship but not in the catalog")
        text, found = scrub_doc((Path(catalog) / source).read_text(), personas, source)
        files[source] = (text, [source])
        notes += found
    return files, notes
