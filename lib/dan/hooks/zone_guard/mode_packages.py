from dan.hooks.patch_paths import patch_paths
from dan.hooks.tool_kind import tool_kind
from dan.hooks.zone_guard.check_command import check_command
from dan.hooks.words.config import CCWUJI_ROUTE, PKG_ROUTE
from dan.model.errors import Denied
from dan.hooks.zone_guard.director_refusal import director_refusal
from dan.hooks.zone_guard.seat_agent import seat_agent
from dan.hooks.zone_guard.jin_write import jin_write
from dan.hooks.zone_guard.lead_beat import lead_beat
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.unreadable_input import unreadable_input
from dan.hooks.zone_guard.staff_refusal import staff_refusal


def _staff_write(ctx, path, cwd, how):
    jin = jin_write(ctx, path, cwd, how)
    if jin or not path:
        return jin
    why = staff_refusal(ctx, resolve(ctx, path, cwd))
    return f"{how} {why}" if why else None


def _why(ctx, name, inp, cwd):
    """The refusal for this tool call, or None. An apply_patch is judged as a tool write of each path its headers
    name."""
    if seat_agent(ctx) == "director":
        why = director_refusal(ctx, name, inp, cwd)
        if why:
            return why
    kind = tool_kind(name)
    if kind == "write":
        return _staff_write(ctx, inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "", cwd,
                            f"{name} of")
    if kind == "patch":
        return next((why for path in patch_paths(inp.get("command") or "")
                     if (why := _staff_write(ctx, path, cwd, "apply_patch of"))), None)
    if kind != "shell":
        return None
    try:
        check_command(ctx, inp.get("command", ""), cwd, packages_only=True)
    except Denied as e:
        return str(e)
    return None


def mode_packages(ctx, d):
    """Pretool for sessions outside the full lane check. Bash writes (including redirects), editor writes and
    apply_patch writes respect workshop, request docs and hand-step record protections. Bash also checks package
    managers, du, df, landing verbs and direct test runners; editors and apply_patch also protect Jin receipts. Beat
    the lead record first and exit 2 with the reason on refusal or unreadable input."""
    lead_beat(ctx, d)
    ctx.state.AGENT_ID = d.get("agent_id") or ""
    ctx.state.AGENT_TYPE = d.get("agent_type") or ""
    try:
        why = _why(ctx, d.get("tool_name"), d.get("tool_input") or {}, d.get("cwd") or ctx.cwd)
    except (ValueError, RecursionError) as e:
        why = unreadable_input(e)
    if not why:
        return
    log(ctx, "block", why)
    print(f"Zone guard: {why.removeprefix(PKG_ROUTE).removeprefix(CCWUJI_ROUTE)}", file=ctx.stderr)
    raise SystemExit(2)
