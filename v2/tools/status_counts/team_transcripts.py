"""The main transcripts of one team's sessions (its team folders and its repo folder) and their subagents,
cut to the files modified at or after a given time."""
import glob
import json
from pathlib import Path

from status_counts.project_folder import project_folder


def team_transcripts(projects_root: Path, team: str, repo: str, since: float, *, home: Path) -> list[dict]:
    prefix = project_folder(str(home / "devlop" / f"team-{team}"))
    folders = {*projects_root.glob(glob.escape(prefix) + "-*"), projects_root / project_folder(repo)}
    return [
        {"path": path, "folder": folder, "session_id": path.stem,
         "subagents": _subagents(folder / path.stem / "subagents", since)}
        for folder in sorted(folders)
        for path in _recent(folder.glob("*.jsonl"), since)
    ]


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
