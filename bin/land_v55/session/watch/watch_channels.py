from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def watch_channels(t, team, name):
    if name == "orc":
        chans = [t.general, *[t.lane_channel(n) for n in team["lanes"]],
                 *[t.assistant_channel(a) for a in t.assistants], *[t.link_channel(o) for o in t.links]]
    elif name in t.assistants:
        chans = [t.assistant_channel(name), t.general,
                 *[t.assistant_link_channel(name, o) for o in t.assistant_links(name)]]
    else:
        chans = [t.lane_channel(name), t.general]
    return [c for c in chans if c.exists()]
