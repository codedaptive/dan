"""Team.keep_awake, bound in the class body in team/team.py."""


def keep_awake(self):
    out = {"orc"} | {n for n, a in self.data.assistants.items()
                     if str(a.get("role", "")).lower() == "designer" or a.get("agent") == "director"}
    for name in self.cfg.get("keep_awake", []):
        s = self.session(name)
        if s:
            out.add(s.key)
    return out
