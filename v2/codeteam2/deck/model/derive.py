"""Sets every session's and subagent's flags and the snapshot's alerts, against the alert thresholds."""
from .agent_flags import agent_flags
from .alerts import alerts
from .session_flags import session_flags

# Seconds and GiB. stall_s is the deck's own threshold (12 minutes without a transcript write); child_grace_s keeps a
# child that finished a moment after its parent's last write from counting as something the parent should have seen.
THRESHOLDS = {"stall_s": 720, "blocked_alert_s": 120, "heartbeat_red_s": 60, "disk_red_gb": 50,
              "child_grace_s": 30}


def derive(snap, now, thresholds=None):
    """Set every session's and subagent's flags and the snapshot's alerts, in place; returns the snapshot.
    thresholds override THRESHOLDS key by key."""
    th = {**THRESHOLDS, **(thresholds or {})}
    builds = snap.get("builds") or {}
    for team in snap.get("teams", []):
        for sess in team.get("sessions", []):
            sess["flags"] = session_flags(sess, now, th)
            for agent in sess.get("agents") or []:
                agent["flags"] = agent_flags(agent, sess["agents"], sess, builds.get("procs", {}), now, th,
                                             zit_waits=builds.get("zit_waits"))
    snap["alerts"] = alerts(snap, now, th)
    return snap
