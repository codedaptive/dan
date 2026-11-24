"""The main transcripts of one team's sessions (its team folders, its repo folder and its seats' home folders) and
their subagents, cut to the files modified at or after a given time. A main transcript modified before that time is
kept when one of its subagents was modified at or after it."""
import glob
import json
from collections.abc import Iterable
from pathlib import Path

from status_counts.project_folder import project_folder


def team_transcripts(projects_root: Path, team: str, repo: str, since: float, *, home: Path,
                     homes: Iterable[Path] = ()) -> list[dict]:
    # A coordinator that starts a background lead and ends its turn leaves its own transcript untouched while the
    # lead works, so the lead's activity keeps it.
    return [
        entry for entry in [
            {"path": path, "folder": folder, "session_id": path.stem,
             "subagents": _subagents(folder / path.stem / "subagents", since)}
            for folder in sorted({*_team_folders(projects_root, home / "devlop", team),
                                  projects_root / project_folder(repo),
                                  *(projects_root / project_folder(str(seat)) for seat in homes)})
            for path in sorted(path for path in folder.glob("*.jsonl") if path.is_file())
        ]
        if entry["subagents"] or entry["path"].stat().st_mtime >= since
    ]


def _team_folders(projects_root: Path, devlop: Path, team: str) -> list[Path]:
    """Project folders whose name starts with team-<team>'s folder name. The prefix also matches a sibling team
    whose name extends this one (team-x and team-x-jj), so a folder whose rest names an existing sibling
    directory belongs to that sibling. Whether team-<team> or the rest's entry still exists does not matter."""
    prefix = project_folder(str(devlop / f"team-{team}")) + "-"
    sibling_prefix = f"team-{team}-"
    siblings = [project_folder(entry.name.removeprefix(sibling_prefix))
                for entry in devlop.glob(glob.escape(sibling_prefix) + "*") if entry.is_dir()]
    return [
        folder for folder in projects_root.glob(glob.escape(prefix) + "*")
        if not any(_names_entry(folder.name.removeprefix(prefix), sibling) for sibling in siblings)
    ]


def _names_entry(rest: str, entry: str) -> bool:
    return rest == entry or rest.startswith(entry + "-")


def _recent(paths, since: float) -> list[Path]:
    return sorted(path for path in paths if path.is_file() and path.stat().st_mtime >= since)


def _subagents(folder: Path, since: float) -> list[dict]:
    return [
        {"path": path, "agent_id": path.stem.removeprefix("agent-"), "agent_type": _agent_type(path)}
        for path in _recent(folder.glob("agent-*.jsonl"), since)
    ]


def _agent_type(transcript: Path) -> str:
    meta = transcript.with_suffix(".meta.json")
    if not meta.is_file():
        return "?"
    try:
        return json.loads(meta.read_text()).get("agentType") or "?"
    except json.JSONDecodeError:
        return "?"
