"""The staff sessions the scheduler starts on a tick, outside the lane cap.

A down staff session starts on pending mail (plan passes only real mail) or a wake asked for: the missing-agent check
(check_agents) stops a session and asks for one so it comes back with --resume.
"""


def staff_starts(sessions, status, pending, st, starting) -> list[str]:
    """In session order, the keys of absent staff sessions not in `starting` that have pending mail or a truthy
    st[key]["wake_requested"]."""
    return [k for k, kind in sessions
            if kind == "staff" and status.get(k) == "absent" and k not in starting
            and (pending.get(k) or st.get(k, {}).get("wake_requested"))]
