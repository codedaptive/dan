"""Herdr.agent_identity: the agent process behind a herdr agent, bound in Herdr's class body (herdr/herdr.py)."""
from .herdr_foreground_leader import foreground_leader
from .process_birth import process_birth


def agent_identity(self, target: str) -> dict:
    """{"pid", "birth"} of the agent's process, both None when the pane's shell is in the foreground or herdr
    reports no foreground process group; birth alone is None when the kernel gives no start time for the pid.

    The launch script execs claude, so the pane's foreground process group leader is the agent, and exec keeps
    its pid and start time. A foreground group equal to the shell's pid means no agent is running there."""
    pid, _ = foreground_leader(self, target)
    if pid is None:
        return {"pid": None, "birth": None}
    return {"pid": pid, "birth": process_birth(pid)}
