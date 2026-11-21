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

    HARNESS_RULE = """

## Your work, and what is not yours (Bob, 2026-10-30, widened 2026-11-07; this outranks anything above)

Your work is this team's product, in its repo, to its spec and rulings. How work is built, tested, gated,
committed, pushed and landed is process, and process is team codeteam's: the harness (codeteam, the agent catalog,
role files and agent templates, the team's .claude settings, rules and hooks, Claude Code's and herdr's settings)
and also any process machinery inside your repo (git hooks, gate and push-check scripts, test-runner wrappers,
Makefile guard targets). Never build or change process yourself, and never write a ruling that adds a mechanical
check. When something in the process is slow, wrong or missing, your orchestrator sends team codeteam one REQUEST
(to Orc-Codeteam) with the problem, the evidence and what it costs; team codeteam brings it to Bob, who decides.
Lanes tell their orchestrator, then carry on with the product. Writes to the harness are refused by a hook.
"""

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
