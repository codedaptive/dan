"""Team.session_env, bound in the class body in team/team.py."""


def session_env(self, key):
    """`[v2.session_env.<session>]`: environment for one session only, added after the team's [env]
    (2026-10-29: CLAUDE_AUTO_BACKGROUND_TASKS tried on one lane before the team). The session is named
    by its key or its display name; a value of "" removes a team variable (or the task list id) for that session."""
    return session_overrides(self.cfg, key, self.managed(key))


def session_overrides(cfg, key, s):
    """Match an already enumerated seat without reopening team.json."""
    tab = cfg.get("session_env", {})
    names = {key} | ({s.display, s.agent} if s else set())
    out = {}
    for name, vals in tab.items():
        if name in names:
            out.update({k: str(v) for k, v in vals.items()})
    return out


def apply_overrides(env, overrides, expand):
    """An empty setting removes an inherited value. Expand only entries being applied."""
    for name, value in overrides.items():
        if value:
            env[name] = expand(value)
        else:
            env.pop(name, None)
