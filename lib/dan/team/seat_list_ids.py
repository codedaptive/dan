"""The task list id each seat's launch script gives it."""
from .task_list_env import task_list_env
from .team_session_env import apply_overrides, session_overrides

_VAR = "CLAUDE_CODE_TASK_LIST_ID"


def seat_list_ids(team) -> dict[str, str]:
    """{session key: its CLAUDE_CODE_TASK_LIST_ID} as write_launch_script sets it: task_list_env, then the
    session's [v2.session_env] value ("" removes it, another value replaces it after expansion). A seat with no
    list is left out; {} before any read unless `[v2] status_lists` is the boolean true."""
    if team.cfg.get("status_lists") is not True:
        return {}
    ids = {}
    for s in team.sessions():
        env = task_list_env(team.cfg, team.product, s.key, s.kind, team.data)
        value = session_overrides(team.cfg, s.key, s).get(_VAR)
        if value is not None:
            apply_overrides(env, {_VAR: value}, team.expand)
        if _VAR in env:
            ids[s.key] = env[_VAR]
    return ids
