from dan.model.errors import Denied
from dan.hooks.zone_guard.unreadable_input import unreadable_input


def decide(ctx, name, inp, cwd):
    """None when allowed, else the reason; ctx.state.ASK is set to the refusal's (path, kind), or None. A tool write under
    validation/jin/ in a ccjin team is judged first, by jin_write, and leaves ctx.state.ASK None."""
    ctx.state.ASK = None
    try:
        if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            from dan.hooks.zone_guard.check_write import check_write
            path = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or ""
            from dan.hooks.zone_guard.jin_write import jin_write
            why = jin_write(ctx, path, cwd, f"{name} of")
            if why:
                return why
            check_write(ctx, path, cwd, f"{name} of", literal=True)   # a tool's path is literal: no shell expands it
        elif name == "Bash":
            from dan.hooks.zone_guard.check_command import check_command
            check_command(ctx, inp.get("command", ""), cwd)
    except Denied as e:
        ctx.state.ASK = e.ask
        return str(e)
    except (ValueError, RecursionError) as e:   # raised past here, zone-guard.py's catch-all would let the call run
        return unreadable_input(e)
    return None
