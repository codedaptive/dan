from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def post(t, channel_path: Path, sender, kind, to, text):
    """Record the message in the channel's log (the team's record) and deliver
    it to the inboxes of the sessions it concerns."""
    line = f"{host.datetime.now():%Y-%m-%d %H:%M} | {sender} | {kind} {to} | {text}\n"
    channel_path.parent.mkdir(parents=True, exist_ok=True)
    with channel_path.open("a") as f:      # one small append per message
        f.write(line)
    team = host.load_json(t.team_file, None)
    if team:
        host.deliver(t, team, host.chan_key(t, team, channel_path), sender, kind, to, text)
    return line
