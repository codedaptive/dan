from dan.hooks.patch_paths import patch_paths
from dan.hooks.tool_kind import tool_kind
from dan.model.errors import Denied
from dan.hooks.zone_guard.unreadable_input import unreadable_input


def _tool_write(ctx, path, cwd, label):
    from dan.hooks.zone_guard.check_write import check_write
    from dan.hooks.zone_guard.jin_write import jin_write
    why = jin_write(ctx, path, cwd, label)
    if why:
        return why
    check_write(ctx, path, cwd, label, literal=True)
    return None


def decide(ctx, name, inp, cwd):
    """None when allowed, else the reason; ctx.state.ASK is set to the refusal's (path, kind), or None. A tool write under
    validation/jin/ in a ccjin team is judged first, by jin_write, and leaves ctx.state.ASK None. An apply_patch is
    judged as a tool write of each path its headers name."""
    ctx.state.ASK = None
    kind = tool_kind(name)
    try:
        if kind == "write":
            return _tool_write(ctx, inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "", cwd,
                               f"{name} of")
        if kind == "patch":
            for path in patch_paths(inp.get("command") or ""):
                why = _tool_write(ctx, path, cwd, "apply_patch of")
                if why:
                    return why
        elif kind == "shell":
            from dan.hooks.zone_guard.check_command import check_command
            check_command(ctx, inp.get("command", ""), cwd)
    except Denied as e:
        ctx.state.ASK = e.ask
        return str(e)
    except (ValueError, RecursionError) as e:
        return unreadable_input(e)
    return None
