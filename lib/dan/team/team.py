"""The loop's team, with the seat source and I/O supplied by the program."""
from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.launch import expand_value
from dan.manifest.runtime import runtime_settings
from dan.model.team import TeamSettings
from dan.model.team_name import team_name

if TYPE_CHECKING:
    from collections.abc import Callable

    from dan.ports.cli_probe import CliProbe
    from dan.ports.proc import Proc
    from dan.ports.team import TeamPorts


class Team:
    proc: Proc | None = None
    probe_factory: Callable[..., CliProbe] | None = None
    post: Callable[[Path, str, str, str, str], str] | None = None

    def __init__(self, manifest: str, settings: TeamSettings, ports: TeamPorts):
        self.manifest = manifest
        self.settings = settings
        self.ports = ports
        self.data = ports.seats.data
        self.team_json = ports.seats.team_json
        self.expand = partial(expand_value, root=self.data.root, home=self.data.home,
                              expanduser=partial(ports.files.expanduser, strict=True))
        m = self.data.manifest
        self.cfg = dict(m.get("v2", {}))
        self.product = team_name(m.get("product"), Path(manifest).stem)
        self.home = self.data.home
        self.dir = self.home / "v2"
        ports.files.ensure_folder(self.dir / "launch")
        vars(self).update(runtime_settings(self.cfg, m.get("session_cache_ttl", "1h")))

    from .team_sessions import sessions
    from .team_answering import answering
    from .team_session import session
    from .team_managed import managed

    USER_NAMES = {"bob", "user", "the-user", "human"}

    from .team_is_user import is_user
    from .team_resolve_recipient import resolve_recipient
    from .team_mirror_to_channel_log import mirror_to_channel_log

    # ------------------------------------------------------------------ roles and launch
    # Role templates are v2-native since 2026-11-01 (Bob: rewritten to mechanics only; mail arrives as
    # [codeteam] prompts, no watcher). REWRITES stays as the hook for any future runtime sentence that
    # must differ between rendered files and templates; it is empty.
    REWRITES = []

    from .team_rewrite_role import rewrite_role

    from .team_render_roles import render_roles
    from .team_approve_dirs import approve_dirs
    from .team_state_path import state_path
    from .team_read_state import _read_state
    from .team_load_state import load_state
    from .team_state_lock import state_lock
    from .team_write_state import _write_state
    from .team_save_state import save_state
    from .team_update_state import update_state
    from .team_session_env import session_env
    from .team_keep_awake import keep_awake
    from .team_cap import cap
    from .team_halted import halted
    from .team_held import held
    from .team_seat_env import seat_env
    from .team_launch_refusal import launch_refusal
    from .team_write_launch_script import write_launch_script
