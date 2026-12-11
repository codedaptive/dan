"""Herdr.agent_process: the agent's process with its command line, bound in Herdr's class body (herdr/herdr.py)."""
from .process_birth import process_birth


def agent_process(self, target: str) -> dict:
    """{"pid", "birth", "argv"} of the pane's foreground process group leader; pid and birth None and argv []
    when the pane's shell is in the foreground or herdr reports no foreground process group. argv is [] when no
    foreground process herdr lists has the leader's pid.

    The pid is the group leader's, the one agent_identity reads, so an identity recorded from this result
    matches later identity checks."""
    pane = self.agent_get(target)["pane_id"]
    info = self.run("pane", "process-info", "--pane", pane)["process_info"]
    pid = info.get("foreground_process_group_id")
    if pid is None or pid == info.get("shell_pid"):
        return {"pid": None, "birth": None, "argv": []}
    argv = next((p.get("argv", []) for p in info.get("foreground_processes", []) if p.get("pid") == pid), [])
    return {"pid": pid, "birth": process_birth(pid), "argv": argv}
