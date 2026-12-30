"""A Codex seat's launch, prepared before the seat has a pane (SPEC v5.5 §33 step 1)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.harness import Harness, Selection
from dan.model.team import Session
from dan.paths.manifest_stem import manifest_stem
from dan.team.seat_codex_home import seat_codex_home
from dan.team.team_seat_model import seat_model
from dan.team.team_seat_recovery import seat_recovery

from .codex_bin import codex_bin
from .codex_plugin_root import codex_plugin_root
from .codex_thread_id import codex_thread_id
from .codex_version import codex_version
from .prepare_point import launch_context
from .refuse_codex_launch import refuse_codex_launch
from .verified_codex_repo_root import verified_codex_repo_root

if TYPE_CHECKING:
    from .runtime import Runtime


def _version_fault(rt: Runtime, codex: str, recorded: str) -> str | None:
    binary = codex_version(rt.ports.proc, codex)
    if binary == recorded:
        return None
    return ("codex-version-unreadable" if binary is None
            else f"codex-version-mismatch: binary {binary}, record {recorded}")


def codex_launch(rt: Runtime, s: Session, rec: dict) -> dict | None:
    """Write the seat profile and return write_launch_script's Codex arguments plus the profile's path under
    "profile" and the version fault's reason or None under "version_fault" (verify_codex_launch takes both out),
    or None when the seat must not start."""
    record = rt.team.settings.install_record
    codex = codex_bin(record)
    if codex is None:
        return refuse_codex_launch(
            rt, s, rec, str(record) if isinstance(record, Exception) else "codex-binary-unrecorded")
    version_fault = _version_fault(rt, codex, record["harness_bin"]["codex"]["version"])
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
        return refuse_codex_launch(rt, s, rec, "codex-plugin-missing")
    target = rt.team.ports.seats.launch_target(rt.team.team_json(), s.key)
    selection = Selection(Harness.CODEX, seat_model(rt.team, s, target.model))
    thread = codex_thread_id(rt.files, ctx, s.key)
    try:
        instructions = rt.files.read_text(target.role)
        if thread is None:
            recovery = seat_recovery(rt.files, rt.team.product, rt.team.manifest, s.display, target.session_dir)
            instructions = f"{instructions}\n\n{recovery}"
        profile = rt.team.codex_profile_write(
            manifest_stem(str(rt.team.manifest)), s.key, instructions, environ=env, codex=codex,
            folder=str(target.cwd), selection=selection, policy=rt.team.read_codex_policy(),
            hooks_file=rt.files.read_bytes(root / "hooks" / "hooks.json"),
            trusted_hooks_sha256=record["codex_hooks_sha256"], team_root=str(rt.team.data.root),
            approved_repo_root=verified_codex_repo_root(
                rt.ports.session_git, rt.team.expand(rt.team.data.manifest["repo"]), str(target.cwd)))
    except CodexLaunchRefused as exc:
        return refuse_codex_launch(rt, s, rec, exc.reason)
    except OSError as exc:
        return refuse_codex_launch(rt, s, rec, str(exc))
    argv = rt.team.codex_launch_argv(codex, str(target.cwd), profile.name.removesuffix(".config.toml"), selection,
                                     thread)
    return {"exec_argv": argv, "thread_id": thread, "codex_home": str(home), "profile": profile,
            "version_fault": version_fault}
