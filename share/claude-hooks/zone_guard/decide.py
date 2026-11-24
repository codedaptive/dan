from zone_guard import state
from zone_guard.check_command import check_command
from zone_guard.check_write import check_write
from zone_guard.denied import Denied


def decide(name, inp, cwd):
    """None when allowed, else the reason; state.ASK is set to the refusal's (path, kind), or None."""
    state.ASK = None
    try:
        if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            path = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or ""
            check_write(path, cwd, f"{name} of", literal=True)   # a tool's path is literal: no shell expands it
        elif name == "Bash":
            check_command(inp.get("command", ""), cwd)
    except Denied as e:
        state.ASK = e.ask
        return str(e)
    return None
