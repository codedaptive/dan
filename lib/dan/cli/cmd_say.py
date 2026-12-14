from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.mail import FLAG_NO_WAKE, RUNTIME
from dan.team.append_channel_line import append_channel_line
from dan.team.say_unknown import unknown_names
from dan.team.sender_refusal import sender_refusal
from dan.timefmt.stamp import Stamp, stamp

from .for_creator import for_creator
from .forward import forward
from .link_target import link_target
from .other_team import other_team
from .say_hint import say_hint

TYPES = ("REQUEST", "ANSWER", "NOTE", "STATUS", "BUG", "PUSHED", "DONE", "READY")


def cmd_say(ports, team, rt, a):
    kind = a.type.upper()
    if kind not in TYPES and kind != RUNTIME:
        raise SystemExit(f"type must be one of {', '.join(TYPES)}")
    text = " ".join(a.text)
    t = ports.channels(team)
    no_wake = getattr(a, "no_wake", False)     # nudge's namespace has no --no-wake
    why = sender_refusal(ports.files, ports.open_team, team, a, kind, text, ports.env)
    if why:
        raise SystemExit(why)
    ext = a.channel in t.assistants and not t.managed(a.channel)
    if a.channel.startswith("link:") or ext:
        _say_link(ports, team, rt, a, kind, text, ext, no_wake)
        return
    if team.is_user(a.to):
        # For Bob: kept in the store and the log, shown by status, and a herdr notification.
        mid = rt.store.add(a.channel, a.sender, kind, a.to, "user", text)
        team.mirror_to_channel_log(a.channel, a.sender, kind, a.to, text)
        rt.store.mark(mid, "delivered", "for the user")
        rt.herdr.notify(f"codeteam {team.product}: {kind} from {a.sender}", text[:300])
        ports.out(f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | #{mid} | {a.sender} | {kind} {a.to} (for you) | {text}")
        return
    sender = team.session(a.sender)
    if any(n.strip().lower() == "all" for n in a.to.split(",")) and not (sender and sender.key == "orc"):
        orc = seat_name(team.data.manifest, "orchestrator")
        ports.err(f"codeteam: only {orc} messages everyone; this goes to {orc} alone. "
              f"To reach a session, name it: say ... <TYPE> <its name> \"<text>\"")
        a.to = orc
    if a.to.strip().lower() == "all" and sender and sender.key == "orc":
        ids = []
        for s in team.sessions():
            if s.key == "orc":
                continue
            mid = rt.store.add(a.channel, a.sender, kind, "all", s.key, text, flags=FLAG_NO_WAKE)
            rt.store.mark(mid, "queued", "broadcast")
            ids.append(mid)
        team.mirror_to_channel_log(a.channel, a.sender, kind, "all", text)
        ports.out(f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | #{ids[0] if ids else '-'}..#{ids[-1] if ids else '-'} | "
              f"{a.sender} | {kind} all -> every awake session | {text}")
        return
    # TO may list several sessions (v1: `Nagatha,Kong`): one message each (found in the factory smoke run).
    names = [n.strip() for n in a.to.split(",") if n.strip()] or [a.to]
    unknown = unknown_names(team, names, sender, a.channel, lambda n: other_team(ports, team, n, kind) is not None)
    if unknown:
        raise SystemExit(f"codeteam2 say: no session named {', '.join(unknown)} in team {team.product}, so this would reach "
                 f"no one; nothing was sent. For a session of another team, give that team's manifest: "
                 f"codeteam2 say <its manifest> {a.channel} {a.sender} {kind} <name> \"<text>\"")
    targets = []
    for n in list(names):
        m = other_team(ports, team, n, kind)
        if m:
            forward(ports, team, rt, a, kind, n, m, text)
            names.remove(n)
    if not names:
        return
    taken = []
    for n in names:
        if for_creator(ports, team, a, kind, n, text):
            taken.append(n)
            mid = rt.store.add(a.channel, a.sender, kind, n, "codeteam", text)
            rt.store.mark(mid, "delivered", f"for the creator: {ports.inbox}")
            team.mirror_to_channel_log(a.channel, a.sender, kind, n, text)
            rt.herdr.notify(f"codeteam {team.product}: {kind} for the creator from {a.sender}", text[:300])
            ports.out(f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | #{mid} | {a.sender} | {kind} {n} -> the creator's "
                  f"inbox ({ports.inbox}) | {text}")
            continue
        if n.lower() == "codeteam":
            continue            # an answer to codeteam itself (an idle check): recorded, delivered to no session
        s = team.resolve_recipient(n, a.channel)
        if sender and s.key == sender.key:
            continue            # never the sender (v1's rule): Designer-Moot's "idle" came back to it (2026-10-27)
        if s.key not in [t.key for t in targets]:
            targets.append(s)
    if not targets:
        if len(taken) == len(names):
            return              # each name was the creator's: recorded once there (it was twice before 2026-11-12)
        mid = rt.store.add(a.channel, a.sender, kind, a.to, "codeteam", text)
        rt.store.mark(mid, "delivered", "for codeteam; no session")
        team.mirror_to_channel_log(a.channel, a.sender, kind, a.to, text)
        ports.out(f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | #{mid} | {a.sender} | {kind} {a.to} (recorded) | {text}")
        return
    ids = []
    for s in targets:
        ids.append(rt.store.add(a.channel, a.sender, kind, a.to, s.key, text,
                                flags=FLAG_NO_WAKE if no_wake else 0))
    team.mirror_to_channel_log(a.channel, a.sender, kind, a.to, text)   # exactly v1's line: v1 parses it (READY)
    ports.out(f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | #{','.join(map(str, ids))} | {a.sender} | {kind} {a.to} -> "
          f"{', '.join(t.display for t in targets)} | {text}")


def _say_link(ports, team, rt, a, kind, text, ext, no_wake):
    """A `link:<name>` or external assistant channel. A linked team, a linked assistant session of another team, and
    a sender's own assistant link get the message through the other team's own say (forward), and after a successful
    forward that link's log gets v1 post's line for it. Only this team's external assistant channels go through v1's
    post, which logs the channel and drops it in the recipient's inbox."""
    t = ports.channels(team)
    if ext:
        if no_wake:
            raise SystemExit(f"codeteam2 say: --no-wake cannot reach {a.channel}: v1's post carries no hold; "
                     f"nothing was sent. Send it without --no-wake.")
        ports.out(ports.post(t, t.assistant_channel(a.channel), a.sender, kind, a.to, " ".join(text.split())), end="")
        return
    other = a.channel[5:]
    target = link_target(ports, team, other)
    s = team.session(a.sender)
    name = s.display if s else a.sender
    if other in t.assistant_links(name):
        log = t.assistant_link_channel(name, other)
    elif other in t.links:
        log = t.link_channel(other)
    else:
        raise SystemExit(f"{a.channel}: no such link for {a.sender} (links: {', '.join(t.links) or 'none'}). "
                 f"For another team, send it with: {say_hint(ports, target, a.sender, kind, text)}")
    if not target:
        raise SystemExit(f"{a.channel}: no manifest beside {team.manifest} or in the checkout's teams/ folder holds "
                 f"team or assistant {other}; nothing was sent. Send it to that team with: "
                 f"{say_hint(ports, target, a.sender, kind, text)}")
    if not forward(ports, team, rt, a, kind, a.to, target[0], text, to=target[1]):
        raise SystemExit(1)
    append_channel_line(ports.files, ports.clock, log, a.sender, kind, a.to, text)
