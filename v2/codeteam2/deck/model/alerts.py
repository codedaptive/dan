"""Every alert condition that holds in a snapshot now: disk, team loops, caps, build output, sessions and subagents."""

# The folders of a worktree that hold build output.
BUILD_PARTS = ("cargo-target", "target", ".build")


def _age(seconds):
    seconds = int(seconds)
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m" if seconds >= 3600 else \
        f"{seconds // 60}m{seconds % 60:02d}s" if seconds >= 60 else f"{seconds}s"


def _alert(kind, team, session, subject, text, since):
    return {"key": f"{kind}:{team or ''}:{subject}", "kind": kind, "team": team, "session": session,
            "text": text, "since": since}


def _agent_alerts(team, sess, now):
    out = []
    for agent in sess.get("agents") or []:
        flags = agent.get("flags") or {}
        who = f"{sess.get('name')}/{agent.get('type') or 'agent'} {agent.get('description') or ''}".strip()
        if flags.get("stalled"):
            out.append(_alert("stalled", team, sess.get("name"), agent["id"],
                              f"{who} silent {_age(now - agent['last_write'])}", agent["last_write"]))
        if flags.get("waiting_on_finished_child"):
            out.append(_alert("child_finished", team, sess.get("name"), agent["id"],
                              f"{who} waits on a finished child", now))
    return out


def _session_alerts(team, sess, now, th):
    flags, name = sess.get("flags") or {}, sess.get("name")
    out = []
    blocked_for = flags.get("blocked_for_s")
    if blocked_for is not None and blocked_for >= th["blocked_alert_s"]:
        out.append(_alert("blocked", team, name, name, f"{name} blocked {_age(blocked_for)}", now - blocked_for))
    if flags.get("held"):
        mail = sess.get("mail") or {}
        oldest = mail.get("oldest_waiting_s")
        out.append(_alert("held", team, name, name, f"{name} has {mail.get('held')} held message(s)",
                          now if oldest is None else now - oldest))
    if flags.get("waiting_on_finished_child"):
        out.append(_alert("child_finished", team, name, name, f"{name} waits on a finished child", now))
    return out + _agent_alerts(team, sess, now)


def _team_alerts(team, now, th):
    name = team.get("name")
    out = []
    beat = team.get("heartbeat_age_s")
    if team.get("state") == "up" and beat is not None and beat > th["heartbeat_red_s"]:
        out.append(_alert("heartbeat", name, None, "loop", f"{name} loop heartbeat {_age(beat)} old", now))
    if team.get("cap") is not None and team.get("lanes_running", 0) > team["cap"]:
        out.append(_alert("over_cap", name, None, "cap",
                          f"{name} has {team['lanes_running']} lanes awake over its cap of {team['cap']}", now))
    for wt in (team.get("disk") or {}).get("worktrees", []):
        gb = sum((wt.get("parts") or {}).get(p, 0) for p in BUILD_PARTS)
        if gb > th["build_out_alert_gb"]:
            out.append(_alert("build_output", name, None, wt["path"], f"{wt['path']} build output {gb:.1f} GiB", now))
    for sess in team.get("sessions", []):
        out += _session_alerts(name, sess, now, th)
    return out


def alerts(snap, now, th):
    """Every condition that holds now, newest first (by since); key = kind + team + session, agent or path."""
    out = []
    free = (snap.get("volume") or {}).get("free_gb")
    if free is not None and free < th["disk_red_gb"]:
        out.append(_alert("disk_low", None, None, "volume", f"free disk {free:.0f} GiB", now))
    for team in snap.get("teams", []):
        out += _team_alerts(team, now, th)
    return sorted(out, key=lambda a: -a["since"])
