"""The check, just before a Codex seat starts, that its prepared launch still matches its files (SPEC v5.5 §33
step 1)."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.manifest.seats import loop_seat_name
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.paths.manifest_stem import manifest_stem
from dan.team.record_seat_fault import record_seat_fault

from .codex_plugin_root import codex_plugin_root
from .orc_send import orc_send
from .refuse_codex_launch import refuse_codex_launch

if TYPE_CHECKING:
    from .runtime import Runtime


def verify_codex_launch(rt: Runtime, s: Session, st: dict, codex: dict) -> bool:
    """False refuses the start. `codex` is codex_launch's result, or empty for a seat that is not Codex. Its
    "profile" and "version_fault" entries are taken out, which leaves write_launch_script's arguments. The version
    fault is recorded only for a start that goes ahead."""
    if not codex:
        return True
    rec = st[s.key]
    version_fault = codex.pop("version_fault")
    reason = _changed(rt, s, rec, codex.pop("profile"), codex["codex_home"])
    if reason:
        refuse_codex_launch(rt, s, rec, reason)
        return False
    rec["codex_launch_refused"] = None
    if version_fault:
        home = rt.ports.child_env().get("HOME")
        record_seat_fault(
            rt.files, rt.clock, fault_log_path(home) if home else None, reason=version_fault, folder=str(s.cwd),
            log=rt.log, who=s.display, orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"),
            send=orc_send(rt))
    return True


def _changed(rt: Runtime, s: Session, rec: dict, profile: Path, home: str) -> str | None:
    """The refusal reason, or None. A file that cannot be read counts as changed."""
    try:
        stem = codex_profile_stem(manifest_stem(str(rt.team.manifest)), s.key, rt.files.read_bytes(profile))
    except OSError:
        return "profile-changed"
    if profile.name != f"{stem}.config.toml":
        return "profile-changed"
    root = codex_plugin_root(rt, s, rec, {"CODEX_HOME": home})
    try:
        hooks = None if root is None else rt.files.read_bytes(root / "hooks" / "hooks.json")
    except OSError:
        hooks = None
    trusted = rt.team.settings.install_record["codex_hooks_sha256"]
    if hooks is None or hashlib.sha256(hooks).hexdigest() != trusted:
        return "codex-trust-stale"
    return None
