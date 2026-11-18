"""The main transcripts of one team's sessions (its team folders and its repo folder) and their subagents,
cut to the files modified at or after a given time."""
import glob
import json
from pathlib import Path

from status_counts.project_folder import project_folder


def team_transcripts(projects_root: Path, team: str, repo: str, since: float, *, home: Path) -> list[dict]:
    folders = {*_team_folders(projects_root, home / "devlop" / f"team-{team}"), projects_root / project_folder(repo)}
    return [
        {"path": path, "folder": folder, "session_id": path.stem,
         "subagents": _subagents(folder / path.stem / "subagents", since)}
        for folder in sorted(folders)
        for path in _recent(folder.glob("*.jsonl"), since)
    ]


def _team_folders(projects_root: Path, team_dir: Path) -> list[Path]:
    """Project folders of working directories inside team_dir. The name prefix alone also matches a sibling
    team whose name extends this one (team-x and team-x-jj), so the rest must name an entry of team_dir."""
    if not team_dir.is_dir():
        return []
    prefix = project_folder(str(team_dir)) + "-"
    entries = [project_folder(entry.name) for entry in team_dir.iterdir()]
    return [
        folder for folder in projects_root.glob(glob.escape(prefix) + "*")
        if any(_names_entry(folder.name.removeprefix(prefix), entry) for entry in entries)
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
