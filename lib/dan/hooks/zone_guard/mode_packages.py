from dan.hooks.zone_guard.check_command import check_command
from dan.hooks.words.config import CCWUJI_ROUTE, PKG_ROUTE
from dan.model.errors import Denied
from dan.hooks.zone_guard.director_refusal import director_refusal
from dan.hooks.zone_guard.director_seat import director_seat
from dan.hooks.zone_guard.jin_write import jin_write
from dan.hooks.zone_guard.lead_beat import lead_beat
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.manifest_fault import ManifestFault
from dan.hooks.zone_guard.memory_tool import memory_tool
from dan.hooks.zone_guard.read_tools import READ_TOOLS
from dan.hooks.zone_guard.ting_tool import ting_tool
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.unreadable_input import unreadable_input
from dan.hooks.zone_guard.staff_refusal import staff_refusal


def _edit_why(ctx, name, inp, cwd):
    path, how = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "", f"{name} of"
    jin = jin_write(ctx, path, cwd, how)
    if jin or not path:
        return jin
    p = resolve(ctx, path, cwd)
    why = staff_refusal(ctx, p)
    return f"{how} {why}" if why else None


def _fault_allows(name: object) -> bool:
    if not isinstance(name, str):
        return False
    if name in READ_TOOLS or ting_tool(name):
        return True
    found = memory_tool(name)
    return found is not None and found[1] == "read"


def _why(ctx, name, inp, cwd):
    seat = director_seat(ctx)
    if isinstance(seat, ManifestFault):
        if not _fault_allows(name):
            return seat.refusal
    elif seat:
        why = director_refusal(ctx, name, inp, cwd)
        if why:
            return why
        match name.split("__"):
            case ["mcp", server, "moot_file_memory"] if "moot" in server:
                return None

    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return _edit_why(ctx, name, inp, cwd)
    if name != "Bash":
        from dan.hooks.zone_guard.memory_call_refusal import memory_call_refusal
        return memory_call_refusal(ctx, name, inp, cwd)
    try:
        check_command(ctx, inp.get("command", ""), cwd, packages_only=True)
    except Denied as e:
        return str(e)
    return None


def mode_packages(ctx, d):
    """Pretool for sessions outside the full lane check. Bash writes (including redirects) and editor writes
    respect workshop and request docs protections. The designer is exempt; the docs seat is exempt for workshop
    files and request SPEC files, not request INTERFACE files. Bash also checks package
    managers, du, df, landing verbs and direct test runners; editors also protect Jin receipts. Beat the lead
    record first and exit 2 with the reason on refusal or unreadable input."""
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
