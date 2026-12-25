from dan.buildq.dependencies import SlotPorts
from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.slot.tree_fingerprint import tree_fingerprint
from dan.buildq.twin_match import twin_match
from dan.buildq.slot.worktree import build_worktree


def running_twin(ports: SlotPorts, name: str, args: list[str], job: dict) -> bool:
    if name not in SHARED_RUNNING:
        return False
    caller = {"worktree": build_worktree(ports), "cwd": str(ports.cwd), "command": [name, *args],
              "tool": name, "fingerprint": tree_fingerprint(ports)}
    return twin_match(caller, job)
