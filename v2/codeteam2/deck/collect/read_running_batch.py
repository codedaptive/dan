"""read_running_batch: per team, the work orders of the integration batches running now, from the build queues'
stage records."""
import json
from pathlib import Path

# The build queue admits an integration batch as a stage record named "integration step of a, b, c", with no wos
# key: the members come from the name.
_PREFIX = "integration step of "


def _team(args) -> str | None:
    """The manifest stem codeteam-land was started with (`... <checkout>/teams/<stem>.toml queue-run`): the stem,
    not the path, since the checkout may differ from the deck's. None when args name no .toml."""
    return next((Path(token).stem for token in args.split() if token.endswith(".toml")), None)


def read_running_batch(folders, ps) -> dict[str, set[str]]:
    """Team (manifest stem) -> the wos named by each build queue folder's <parent>/restart/stages/*.json whose name
    starts with _PREFIX and whose pid is in ps, the team read from that pid's args. ps None (ps failed) gives {}; a
    record whose args name no .toml is left out, so a bare name never shows as another team's batch; a record that
    cannot be read, or whose pid is not an int, is skipped."""
    running = {}
    if ps is None:
        return running
    for folder in folders:
        for path in (Path(folder).parent / "restart" / "stages").glob("*.json"):
            try:
                row = json.loads(path.read_text())
            except (OSError, ValueError):
                continue
            name = row.get("name") if isinstance(row, dict) else None
            if not (isinstance(name, str) and name.startswith(_PREFIX) and isinstance(row.get("pid"), int)
                    and row["pid"] in ps):
                continue
            team = _team(ps[row["pid"]]["args"])
            if team is not None:
                running.setdefault(team, set()).update(name[len(_PREFIX):].split(", "))
    return running
