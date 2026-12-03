from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def deliver(t, team, chan, sender, kind, to, text):
    """Copy a message into the inbox of each session it concerns.
    general: the orchestrator always; for TO=all, every staff session and
    assistant (held: it does not wake them); else the sessions named in TO.
    lane:/assistant: channels: the owner, the orchestrator and the sessions
    named in TO. Links: the other side only. Names in TO and the sender match
    without regard to case. Never the sender."""
    msg = {"time": f"{host.datetime.now():%Y-%m-%d %H:%M}", "team": t.product, "chan": chan,
           "from": sender, "type": kind, "to": to, "text": text}
    boxes = set()
    keys = set()
    named = {k for w in to.split(",") if (k := host.session_of(t, team, w))}
    if chan == "general":
        keys.add("orc")
        keys |= set(t.staff()) | set(t.assistants) if to.strip() == "all" else named
    elif chan.startswith("lane:"):
        keys |= {"orc", chan[5:]} | named
    elif chan.startswith("assistant:"):
        keys |= {"orc", chan[10:]} | named
    elif chan.startswith("link:") or chan.startswith("alink:"):
        other = chan.split(":")[-1]
        box = host.peer_inbox(t, other)
        if box:
            boxes.add(box)
    keys.discard(host.session_of(t, team, sender))
    boxes |= {t.inbox(k) for k in keys}
    for b in boxes:
        host.drop(b, msg)
