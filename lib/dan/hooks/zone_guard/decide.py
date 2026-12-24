from dan.model.errors import Denied
from dan.hooks.zone_guard.unreadable_input import unreadable_input


def decide(ctx, name, inp, cwd):
    ctx.state.ASK = None
    try:
        if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            from dan.hooks.zone_guard.check_write import check_write
            path = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or ""
            from dan.hooks.zone_guard.jin_write import jin_write
            why = jin_write(ctx, path, cwd, f"{name} of")
            if why:
                return why
            from dan.hooks.words.config import PKG_ROUTE
            from dan.hooks.words.deny import deny
            from dan.hooks.zone_guard.layout_write_refusal import layout_write_refusal
            check_write(ctx, path, cwd, f"{name} of", literal=True)
            if why := layout_write_refusal(ctx, path, cwd):
                deny(f"{PKG_ROUTE}{name} of `{path}`: {why}")
        elif name == "Bash":
            from dan.hooks.zone_guard.check_command import check_command
            check_command(ctx, inp.get("command", ""), cwd)
        else:
            from dan.hooks.zone_guard.memory_call_refusal import memory_call_refusal
            return memory_call_refusal(ctx, name, inp, cwd)
    except Denied as e:
        ctx.state.ASK = e.ask
        return str(e)
    except (ValueError, RecursionError) as e:
        return unreadable_input(e)
    return None
