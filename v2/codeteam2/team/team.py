"""The Team class (the package docstring says what a team is). Each method is in team_<method>.py beside this file;
the class attributes stay here."""


class Team:
    from .team_init import __init__

    # ------------------------------------------------------------------ sessions
    from .team_team_json import team_json
    from .team_sessions import sessions
    from .team_session import session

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
    from .team_launch_settings import launch_settings
    from .team_ctx_env import ctx_env
    from .team_write_launch_script import write_launch_script
