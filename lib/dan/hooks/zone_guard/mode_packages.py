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


def _why(ctx, name, inp, cwd):
    """The refusal for this tool call, or None."""
    if seat_agent(ctx) == "director":
        why = director_refusal(ctx, name, inp, cwd)
        if why:
            return why
    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path, how = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "", f"{name} of"
        jin = jin_write(ctx, path, cwd, how)
        if jin or not path:
            return jin
        p = resolve(ctx, path, cwd)
        why = staff_refusal(ctx, p)
        return f"{how} {why}" if why else None
    if name != "Bash":
        return None
    try:
        check_command(ctx, inp.get("command", ""), cwd, packages_only=True)
    except Denied as e:
        return str(e)
    return None


def mode_packages(ctx, d):
    """Pretool for sessions outside the full lane check. Bash writes (including redirects) and editor writes
    respect workshop, request docs and hand-step record protections. Bash also checks package
    managers, du, df, landing verbs and direct test runners; editors also protect Jin receipts. Beat the lead
    record first and exit 2 with the reason on refusal or unreadable input."""
    lead_beat(ctx, d)
    ctx.state.AGENT_ID = d.get("agent_id") or ""
    try:
        why = _why(ctx, d.get("tool_name"), d.get("tool_input") or {}, d.get("cwd") or ctx.cwd)
    except (ValueError, RecursionError) as e:
        why = unreadable_input(e)
    if not why:
        return
    log(ctx, "block", why)
    print(f"Zone guard: {why.removeprefix(PKG_ROUTE).removeprefix(CCWUJI_ROUTE)}", file=ctx.stderr)
    raise SystemExit(2)
