from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def deliver(t, team, chan, sender, kind, to, text):
    """Copy a message into the inbox of each session it concerns.
    general: the orchestrator always; sessions named in TO; for TO=all, every
    staff session (held: it does not wake them). lane:/assistant: channels: the
    owner and the orchestrator. Links: the other side. Never the sender."""
    msg = {"time": f"{host.datetime.now():%Y-%m-%d %H:%M}", "team": t.product, "chan": chan,
           "from": sender, "type": kind, "to": to, "text": text}
    boxes = set()
    keys = set()
    if chan == "general":
        keys.add("orc")
        if to.strip() == "all":
            keys |= set(t.staff()) | set(t.assistants)
        else:
            keys |= {k for w in to.split(",") if (k := host.session_of(t, team, w))}
    elif chan.startswith("lane:"):
        keys |= {"orc", chan[5:]}
    elif chan.startswith("assistant:"):
        keys |= {"orc", chan[10:]}
    elif chan.startswith("link:") or chan.startswith("alink:"):
        other = chan.split(":")[-1]
        box = host.peer_inbox(t, other)
        if box:
            boxes.add(box)
    keys.discard(host.session_of(t, team, sender))
    boxes |= {t.inbox(k) for k in keys}
    for b in boxes:
        host.drop(b, msg)
