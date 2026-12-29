from dan.hooks.patch_paths import patch_paths
from dan.hooks.tool_kind import tool_kind
from dan.model.errors import Denied
from dan.hooks.zone_guard.unreadable_input import unreadable_input


def _tool_write(ctx, path, cwd, how):
    from dan.hooks.zone_guard.check_write import check_write
    from dan.hooks.zone_guard.jin_write import jin_write
    why = jin_write(ctx, path, cwd, how)
    if why:
        return why
    from dan.hooks.words.config import PKG_ROUTE
    from dan.hooks.words.deny import deny
    from dan.hooks.zone_guard.layout_write_refusal import layout_write_refusal
    check_write(ctx, path, cwd, how, literal=True)
    if why := layout_write_refusal(ctx, path, cwd):
        deny(f"{PKG_ROUTE}{how} `{path}`: {why}")
    return None


def decide(ctx, name, inp, cwd):
    ctx.state.ASK = None
    kind = tool_kind(name)
    try:
        if kind == "write":
            path = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or ""
            return _tool_write(ctx, path, cwd, f"{name} of")
        if kind == "patch":
            return next((why for path in patch_paths(inp.get("command") or "")
                         if (why := _tool_write(ctx, path, cwd, f"{name} of"))), None)
        if kind == "shell":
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
