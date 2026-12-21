import json
from pathlib import Path, PurePosixPath

from dan.ports.files import Files


def bundle_home(files: Files, claude: Path) -> list[tuple[bool, str, str]]:
    record = json.loads(files.read_text(claude / "catalog.json"))
    rows = [(True, f"agents bundle installed from catalog {record.get('catalog_commit')}", "")]
    for folder, names in record["files"].items():
        for name in names:
            rows.append((files.exists(claude / folder / name),
                         f"bundle file {PurePosixPath(folder, name).as_posix()}",
                         "reinstall the agents bundle (codeteam init)"))
    return rows
