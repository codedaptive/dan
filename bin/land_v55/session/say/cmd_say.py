from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_say(t: Team, args):
    kind = args.type.upper()
    if kind not in host.MESSAGE_TYPES:
        host.sys.exit(f"type must be one of {', '.join(host.MESSAGE_TYPES)}")
    team = host.load_team(t)
    c = args.channel
    if c == "general":
        ch = t.general
    elif c in team["lanes"]:
        ch = t.lane_channel(c)
    elif c in t.assistants:
        ch = t.assistant_channel(c)
    elif c.startswith("link:") and c[5:] in t.assistant_links(args.sender):
        # An assistant with its own link posts there, not on the orchestrators' link.
        ch = t.assistant_link_channel(args.sender, c[5:])
    elif c.startswith("link:") and c[5:] in t.links:
        ch = t.link_channel(c[5:])
    else:
        host.sys.exit(f"channel must be 'general', an assistant ({', '.join(t.assistants)}), "
                 f"a lane, or link:<team> ({', '.join(t.links) or 'no links'})")
    print(host.post(t, ch, args.sender, kind, args.to, " ".join(args.text).replace("\n", " ")), end="")
