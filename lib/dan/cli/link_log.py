from pathlib import Path


def link_log(t, team, sender: str, other: str) -> Path | None:
    session = team.session(sender)
    name = session.display if session else sender
    if other in t.assistant_links(name):
        return t.assistant_link_channel(name, other)
    if other in t.links:
        return t.link_channel(other)
    return None
