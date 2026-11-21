"""Team.session_env, bound in the class body in team/team.py."""


def session_env(self, key):
    """`[v2.session_env.<session>]`: environment for one session only, added after the team's [env]
    (2026-10-29: CLAUDE_AUTO_BACKGROUND_TASKS tried on one lane before the team). The session is named
    by its key or its display name; a value of "" removes a team variable (or the task list id) for that session."""
    tab = self.cfg.get("session_env", {})
    s = self.session(key)
    names = {key} | ({s.display, s.agent} if s else set())
    out = {}
    for name, vals in tab.items():
        if name in names:
            out.update({k: str(v) for k, v in vals.items()})
    return out
