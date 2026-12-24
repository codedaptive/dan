from types import SimpleNamespace

from dan.model.mail import FLAG_NO_WAKE
from dan.team.append_channel_line import append_channel_line
from dan.team.tool_senders import TOOL_SENDERS

from .forward import forward
from .link_log import link_log
from .link_target import link_target
from .other_team import other_team


def retry_forwards(ports, team, rt) -> None:
    pending = (row for target in TOOL_SENDERS for row in rt.store.pending(target))
    for row in sorted(pending, key=lambda message: message["id"]):
        if row["state"] != "queued" or not (row["note"] or "").startswith("forward to "):
            continue
        a = SimpleNamespace(channel=row["channel"], sender=row["sender"], no_wake=bool(row["flags"] & FLAG_NO_WAKE))
        kind, name, text = row["kind"], row["recipient"], row["body"]
        link = a.channel[5:] if a.channel.startswith("link:") else None
        target = _target(ports, team, link, name, kind)
        if not target:
            continue
        manifest, to = target
        sent = forward(ports, team, rt, a, kind, name, manifest, text, to=to, retry_id=row["id"])
        if sent is None:
            return
        if sent and link:
            log = link_log(ports.channels(team), team, a.sender, link)
            if log:
                append_channel_line(ports.files, ports.clock, log, a.sender, kind, name, text)


def _target(ports, team, link, name, kind):
    if link is not None:
        return link_target(ports, team, link)
    manifest = other_team(ports, team, name, kind)
    return (manifest, "orc") if manifest else None
