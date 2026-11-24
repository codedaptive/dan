"""read_running_batch: the work orders of the integration batches running now, from the build queues' stage records."""
import json
from pathlib import Path

# The build queue admits an integration batch as a stage record named "integration step of a, b, c", with no wos
# key: the members come from the name.
_PREFIX = "integration step of "


def read_running_batch(folders, alive) -> set[str]:
    """The wos named by each build queue folder's <parent>/restart/stages/*.json whose name starts with _PREFIX and
    whose pid is alive. alive None (ps failed) gives an empty set; a record that cannot be read is skipped."""
    wos = set()
    if alive is None:
        return wos
    for folder in folders:
        for path in (Path(folder).parent / "restart" / "stages").glob("*.json"):
            try:
                row = json.loads(path.read_text())
            except (OSError, ValueError):
                continue
            name = row.get("name") if isinstance(row, dict) else None
            if isinstance(name, str) and name.startswith(_PREFIX) and row.get("pid") in alive:
                wos.update(name[len(_PREFIX):].split(", "))
    return wos
