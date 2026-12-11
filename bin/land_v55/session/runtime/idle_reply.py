from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def idle_reply(t, team, n, since):
    """'idle', 'busy' or '' from the session's ANSWER to codeteam after `since`."""
    ch = host.session_channel(t, team, n)
    if not ch.exists():
        return ""
    for line in reversed(ch.read_text(errors="ignore").splitlines()[-200:]):
        parts = [x.strip() for x in line.split("|")]
        if len(parts) < 4:
            continue
        try:
            when = host.datetime.strptime(parts[0], "%Y-%m-%d %H:%M").timestamp()
        except ValueError:
            continue
        if when < since - 60:
            break
        if parts[1] in host.own_names(t, n) and host.IDLE_SENDER in parts[2]:
            text = parts[3].lower()
            return "busy" if "busy" in text else "idle" if "idle" in text else ""
    return ""
