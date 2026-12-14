"""Team.keep_awake, bound in the class body in team/team.py."""


def keep_awake(self):
    """Sessions never ended for being idle: the orchestrator and any designer (the sessions the user
    talks to; v1 never typed into them), plus `[v2] keep_awake`."""
    out = {"orc"} | {n for n, a in self.data.assistants.items() if str(a.get("role", "")).lower() == "designer"}
    for name in self.cfg.get("keep_awake", []):
        s = self.session(name)
        if s:
            out.add(s.key)
    return out
