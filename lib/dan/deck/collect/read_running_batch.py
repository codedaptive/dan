"""read_running_batch: per team, the work orders of the integration batches running now, from the build queues'
stage records."""
import json
from pathlib import Path

# The build queue admits an integration batch as a stage record named "integration step of a, b, c", with no wos
# key: the members come from the name.
_PREFIX = "integration step of "


def read_running_batch(ports, folders, ps) -> dict[str | None, set[str]]:
    """Team (manifest stem) -> the wos named by each build queue folder's <parent>/restart/stages/*.json whose name
    starts with _PREFIX and whose pid is in ps. The team is the stem of the record's own `team` (a manifest path):
    the stem, not the path, since land may run from another checkout than the deck's. A record with no `team` key
    goes under None, meaning every team, as land counts it; one whose `team` is not a string counts for no team.
    ps None (ps failed) gives {}; a record that cannot be read, or whose pid is not an int, is skipped."""
    running = {}
    if ps is None:
        return running
    for folder in folders:
        for path in ports.files.glob(Path(folder).parent / "restart" / "stages", '*.json'):
            try:
                row = json.loads(ports.files.read_text(path))
            except (OSError, ValueError):
                continue
            name = row.get("name") if isinstance(row, dict) else None
            if not (isinstance(name, str) and name.startswith(_PREFIX) and isinstance(row.get("pid"), int)
                    and row["pid"] in ps):
                continue
            if "team" not in row:
                team = None
            elif isinstance(row["team"], str):
                team = Path(row["team"]).stem
            else:
                continue
            running.setdefault(team, set()).update(name[len(_PREFIX):].split(", "))
    return running
