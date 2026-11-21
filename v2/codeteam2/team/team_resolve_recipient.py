"""Team.resolve_recipient, bound in the class body in team/team.py."""


def resolve_recipient(self, to, channel):
    """Which session a message is for: the one named in `to`, else the channel's owner,
    else the orchestrator. A message to Bob (the user) has no session: see cmd_say."""
    for name in (to, channel):
        if name:
            s = self.session(name)
            if s:
                return s
    return self.session("orc")
