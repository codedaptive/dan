"""A Codex seat's launch, prepared before the seat has a pane (SPEC v5.5 §33 step 1)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.harness import Harness, Selection
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.paths.manifest_stem import manifest_stem
from dan.team.record_seat_fault import record_seat_fault
from dan.team.seat_codex_home import seat_codex_home
from dan.team.team_seat_env import _model

from .codex_plugin_root import codex_plugin_root
from .codex_thread_id import codex_thread_id
from .orc_send import orc_send
from .prepare_point import launch_context
from .seat_transport import _codex_bin

if TYPE_CHECKING:
    from .runtime import Runtime


def codex_launch(rt: Runtime, s: Session, rec: dict) -> dict | None:
    """Write the seat profile and return write_launch_script's Codex arguments, or None when the seat must not
    start."""
    record = rt.team.settings.install_record
    codex = _codex_bin(record)
    if codex is None:
        return _refuse(rt, s, rec, str(record) if isinstance(record, Exception) else "codex-binary-unrecorded")
    ctx = launch_context(rt.files, rt.team.dir / "launch" / f"{s.key}.sh")
    child_env = rt.ports.child_env()
    merged = ctx | child_env | dict(rt.team.seat_env(s)["exports"])
    env = {name: value for name, value in merged.items() if value is not None}
    home = seat_codex_home(
        rt.files, rt.clock, rt, child_env.get("HOME"), s, rec, env,
        lambda p: rt.files.expand_home(p, env.get("HOME") or rt.files.expanduser("~", strict=True)))
    if home is None:
        return None
    env["CODEX_HOME"] = str(home)
    root = codex_plugin_root(rt, s, rec, {"CODEX_HOME": str(home)})
    if root is None:
        return _refuse(rt, s, rec, "codex-plugin-missing")
    target = rt.team.ports.seats.launch_target(rt.team.team_json(), s.key)
    selection = Selection(Harness.CODEX, _model(rt.team, s, target.model))
    try:
        profile = rt.team.codex_profile_write(
            manifest_stem(str(rt.team.manifest)), s.key, rt.files.read_text(target.role), environ=env, codex=codex,
            folder=str(target.cwd), selection=selection, policy=None,
            hooks_file=rt.files.read_bytes(root / "hooks" / "hooks.json"),
            trusted_hooks_sha256=record["codex_hooks_sha256"], team_root=str(rt.team.data.root))
    except CodexLaunchRefused as exc:
        return _refuse(rt, s, rec, exc.reason)
    except OSError as exc:
        return _refuse(rt, s, rec, str(exc))
    rec["codex_launch_refused"] = None
    thread = codex_thread_id(rt.files, ctx, s.key)
    argv = rt.team.codex_launch_argv(codex, str(target.cwd), profile.name.removesuffix(".config.toml"), selection,
                                     thread)
    return {"exec_argv": argv, "thread_id": thread, "codex_home": str(home)}


def _refuse(rt: Runtime, s: Session, rec: dict, reason: str) -> None:
    if rec.get("codex_launch_refused") == reason:
        return
    home = rt.ports.child_env().get("HOME")
    record_seat_fault(
        rt.files, rt.clock, fault_log_path(home) if home else None, reason=reason, folder=str(s.cwd), log=rt.log,
        who=s.display, orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt))
    rt.log(f"{s.display}: not started; Codex launch refused ({reason})")
    rec["codex_launch_refused"] = reason
