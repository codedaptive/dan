from zone_guard import state
from zone_guard.check_command import check_command
from zone_guard.check_write import check_write
from zone_guard.denied import Denied
from zone_guard.jin_write import jin_write
from zone_guard.unreadable_input import unreadable_input


def decide(name, inp, cwd):
    """None when allowed, else the reason; state.ASK is set to the refusal's (path, kind), or None. A tool write under
    validation/jin/ in a ccjin team is judged first, by jin_write, and leaves state.ASK None."""
    state.ASK = None
    try:
        if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            path = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or ""
            why = jin_write(path, cwd, f"{name} of")
            if why:
                return why
            check_write(path, cwd, f"{name} of", literal=True)   # a tool's path is literal: no shell expands it
        elif name == "Bash":
            check_command(inp.get("command", ""), cwd)
    except Denied as e:
        state.ASK = e.ask
        return str(e)
    except (ValueError, RecursionError) as e:   # raised past here, zone-guard.py's catch-all would let the call run
        return unreadable_input(e)
    return None
