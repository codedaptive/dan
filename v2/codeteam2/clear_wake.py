"""Clear one session's wake in the team's state file."""


def clear_wake(team, key, upto) -> None:
    """Under the state lock, set key's wake_requested on disk to None if it is set and no later than upto; a wake
    asked after upto (a `codeteam2 launch` since the caller's load) is left."""
    with team.state_lock():
        st = team._read_state()
        wake = st.get(key, {}).get("wake_requested")
        if wake and wake <= upto:
            st[key]["wake_requested"] = None
            team._write_state(st)
