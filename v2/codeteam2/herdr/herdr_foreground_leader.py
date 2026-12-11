"""foreground_leader: the pane lookup Herdr.agent_identity and Herdr.agent_process share; a plain function, not
bound on Herdr."""


def foreground_leader(herdr, target: str) -> tuple[int | None, dict]:
    """(pid, process_info) for the agent's pane: pid is its foreground process group leader, None when the pane's
    shell is in the foreground or herdr reports no foreground process group; process_info is herdr's as reported."""
    pane = herdr.agent_get(target)["pane_id"]
    info = herdr.run("pane", "process-info", "--pane", pane)["process_info"]
    pid = info.get("foreground_process_group_id")
    if pid is None or pid == info.get("shell_pid"):
        return None, info
    return pid, info
