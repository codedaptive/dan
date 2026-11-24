"""The task list ids the team's launch scripts give its seats."""
from ..task_list_env import task_list_env
from ..team.team import Team

_VAR = "CLAUDE_CODE_TASK_LIST_ID"


def list_ids(team: Team) -> list[str]:
    """Each seat's CLAUDE_CODE_TASK_LIST_ID as write_launch_script sets it: task_list_env, then the session's
    [v2.session_env] value ("" removes it, another value replaces it after expansion). Sorted, no repeats; []
    before any read unless `[v2] status_lists` is the boolean true."""
    if team.cfg.get("status_lists") is not True:
        return []
    overrides = team.cfg.get("session_env", {})
    ids = set()
    for s in team.sessions():
        env = task_list_env(team.cfg, team.product, s.key, s.kind, team.t)
        # Team.session_env's name match, done here on the sessions already read: Team.session_env looks the
        # session up again, which reads team.json once per seat.
        for name, vals in overrides.items():
            if name in {s.key, s.display, s.agent} and _VAR in vals:
                value = str(vals[_VAR])
                if value:
                    env[_VAR] = team.t.expand(value)
                else:
                    env.pop(_VAR, None)
        if _VAR in env:
            ids.add(env[_VAR])
    return sorted(ids)
