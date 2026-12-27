from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.errors import FileError
from dan.model.team import Session
from dan.paths.codex_home import codex_home
from dan.paths.manifest_stem import manifest_stem

from .prepare_point import launch_context

if TYPE_CHECKING:
    from .runtime import Runtime


def _version(name: str) -> tuple[int, ...] | None:
    parts = name.split(".")
    return tuple(int(p) for p in parts) if all(p.isdigit() for p in parts) else None


def codex_plugin_root(rt: Runtime, s: Session, ctx: dict[str, str] | None = None) -> Path | None:
    """The installed copy of the team's ccdan plugin s's Codex loads: the highest version under
    <CODEX_HOME>/plugins/cache/dan-<team>/ccdan, CODEX_HOME taken from s's launch context (ctx, or read from its
    launch script when None) before the loop's environment, or None when there is none or CODEX_HOME is refused."""
    if ctx is None:
        ctx = launch_context(rt.files, rt.team.dir / "launch" / f"{s.key}.sh")
    env = rt.ports.child_env() | ctx
    try:
        home = codex_home(env, lambda p: rt.files.expand_home(
            p, env.get("HOME") or rt.files.expanduser("~", strict=True)))
    except CodexLaunchRefused:
        return None
    folder = home / "plugins" / "cache" / f"dan-{manifest_stem(str(rt.team.manifest))}" / "ccdan"
    try:
        versions = sorted((v, n) for n in rt.files.list_folder(folder) if (v := _version(n)) is not None)
    except FileError:
        return None
    return folder / versions[-1][1] if versions else None
