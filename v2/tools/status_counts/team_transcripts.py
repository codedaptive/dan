"""The main transcripts of one team's sessions (its team folders, its repo folder and its seats' home folders) and
their subagents, cut to the files modified at or after a given time. A main transcript modified before that time is
kept when one of its subagents was modified at or after it. A folder inside a sibling team's root (team-x-jj for
team-x) belongs to that sibling and is left out, so this team does not count a sibling team's folder."""
import glob
import json
from collections.abc import Callable, Iterable
from pathlib import Path

from status_counts.project_folder import project_folder


def team_transcripts(projects_root: Path, team: str, repo: str, since: float, *, home: Path,
                     homes: Iterable[Path] = ()) -> list[dict]:
    in_sibling = _in_sibling(home / "devlop", team)
    # A coordinator that starts a background lead and ends its turn leaves its own transcript untouched while the
    # lead works, so the lead's activity keeps it.
    return [
        entry for entry in [
            {"path": path, "folder": folder, "session_id": path.stem,
             "subagents": _subagents(folder / path.stem / "subagents", since)}
            for folder in sorted({*_team_folders(projects_root, home / "devlop", team),
                                  projects_root / project_folder(repo),
                                  *(projects_root / project_folder(str(seat)) for seat in homes)})
            if not in_sibling(folder.name)
            for path in sorted(path for path in folder.glob("*.jsonl") if path.is_file())
        ]
        if entry["subagents"] or entry["path"].stat().st_mtime >= since
    ]


def _team_folders(projects_root: Path, devlop: Path, team: str) -> list[Path]:
    """Project folders whose name starts with team-<team>'s folder name, sibling teams' folders included (the
    caller drops those with _in_sibling). Whether team-<team> or a folder's directory still exists does not
    matter."""
    return list(projects_root.glob(glob.escape(project_folder(str(devlop / f"team-{team}")) + "-") + "*"))


def _in_sibling(devlop: Path, team: str) -> Callable[[str], bool]:
    """A test on project folder names: true when the name starts with team-<team>'s folder name and its rest
    names an existing sibling team directory, one whose name extends this team's (team-x-jj for team-x). Such a
    folder belongs to that sibling."""
    prefix = project_folder(str(devlop / f"team-{team}")) + "-"
    sibling_prefix = f"team-{team}-"
    siblings = [project_folder(entry.name.removeprefix(sibling_prefix))
                for entry in devlop.glob(glob.escape(sibling_prefix) + "*") if entry.is_dir()]
    return lambda name: name.startswith(prefix) and any(
        _names_entry(name.removeprefix(prefix), sibling) for sibling in siblings)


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
