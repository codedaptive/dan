from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.errors import FileError
from dan.model.team import Session
from dan.paths.manifest_stem import manifest_stem
from dan.team.seat_codex_home import seat_codex_home

from .prepare_point import launch_context

if TYPE_CHECKING:
    from .runtime import Runtime


def _version(name: str) -> tuple[int, ...] | None:
    parts = name.split(".")
    return tuple(int(p) for p in parts) if all(p.isdigit() for p in parts) else None


def codex_plugin_root(rt: Runtime, s: Session, rec: dict, ctx: dict[str, str] | None = None) -> Path | None:
    if ctx is None:
        ctx = launch_context(rt.files, rt.team.dir / "launch" / f"{s.key}.sh")
    child_env = rt.ports.child_env()
    env = child_env | ctx
    home = seat_codex_home(
        rt.files, rt.clock, rt, child_env.get("HOME"), s, rec, env,
        lambda p: rt.files.expand_home(p, env.get("HOME") or rt.files.expanduser("~", strict=True)),
    )
    if home is None:
        return None
    folder = home / "plugins" / "cache" / f"dan-{manifest_stem(str(rt.team.manifest))}" / "ccdan"
    try:
        versions = sorted((v, n) for n in rt.files.list_folder(folder) if (v := _version(n)) is not None)
    except FileError:
        return None
    return folder / versions[-1][1] if versions else None
