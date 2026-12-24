import json
import os
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from dan.manifest.reader import session_root
from dan.model.team import Session
from dan.ports.files import Files
from dan.ports.hook_team import HookTeam
from dan.manifest.seat_display import seat_display
from dan.manifest.seat_home import seat_home
from dan.team.agent_name import agent_name


@dataclass(frozen=True)
class _HookTeam:
    sessions: tuple[Session, ...]

    def session(self, name: str, /) -> Session | None:
        return next((s for s in self.sessions if s.answers(name)), None)


def team_hook(files: Files, manifest: str | os.PathLike) -> HookTeam:
    m = files.read_manifest(files.expanduser(str(manifest), strict=True))
    root = Path(files.expanduser(session_root(m), strict=True))
    path = root / "team" / "team.json"
    team = json.loads(files.read_text(path))
    if not isinstance(team, dict) or "lanes" not in team:
        raise ValueError(f"{path}: expected an object with lanes")

    assistants = {a["name"]: a for a in m.get("assistants", [])}
    without_home = {
        name for name, a in assistants.items()
        if a.get("external") and not (a.get("home") or a.get("worktree"))
    }
    staff = ["orc", *assistants]
    lanes = list(team["lanes"])
    expand = partial(files.expanduser, strict=True)
    return _HookTeam(tuple(
        Session(
            key, seat_display(m, key, lanes), kind, agent_name(m["product"], key),
            cwd=Path(files.expanduser(m["repo"], strict=True))
            if key == "orc" and "repo" in m else root,
            home=None if key in without_home else seat_home(m, root, key, expand),
        )
        for kind, keys in (("staff", staff), ("lane", lanes))
        for key in keys
    ))
