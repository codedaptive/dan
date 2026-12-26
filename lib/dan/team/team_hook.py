import json
import os
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from dan.manifest.reader import session_root
from dan.model.team import Session
from dan.model.team_name import team_name
from dan.ports.files import Files
from dan.ports.hook_team import HookTeam
from dan.manifest.seat_display import seat_display
from dan.manifest.seat_home import seat_home
from dan.team.agent_name import agent_name
from dan.team.team_external_seat import external_seat


@dataclass(frozen=True)
class _HookTeam:
    sessions: tuple[Session, ...]

    def session(self, name: str, /) -> Session | None:
        return next((s for s in self.sessions if s.answers(name)), None)


def team_hook(files: Files, manifest: str | os.PathLike) -> HookTeam:
    manifest_path = files.expanduser(str(manifest), strict=True)
    m = files.read_manifest(manifest_path)
    product = team_name(m.get("product"), Path(str(manifest)).stem)
    root = Path(files.expanduser(session_root(m, files.resolve(manifest_path).stem), strict=True))
    path = root / "team" / "team.json"
    team = json.loads(files.read_text(path))
    if not isinstance(team, dict) or "lanes" not in team:
        raise ValueError(f"{path}: expected an object with lanes")

    assistants = {a["name"]: a for a in m.get("assistants", [])}
    staff = ["orc", *assistants]
    lanes = list(team["lanes"])
    expand = partial(files.expanduser, strict=True)
    return _HookTeam(tuple(
        external_seat(m, product, root, key, assistants[key], lanes, expand)
        if kind == "staff" and assistants.get(key, {}).get("external") else Session(
            key, seat_display(m, key, lanes), kind, agent_name(product, key),
            cwd=Path(files.expanduser(m["repo"], strict=True))
            if key == "orc" and "repo" in m else root,
            home=seat_home(m, root, key, expand),
        )
        for kind, keys in (("staff", staff), ("lane", lanes))
        for key in keys
    ))
