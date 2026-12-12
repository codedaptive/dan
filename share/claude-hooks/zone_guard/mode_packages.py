import os
import sys

from zone_guard import state
from zone_guard.check_command import check_command
from zone_guard.config import CCWUJI_ROUTE, PKG_ROUTE
from zone_guard.denied import Denied
from zone_guard.docs_files_refusal import docs_files_refusal
from zone_guard.jin_write import jin_write
from zone_guard.lead_beat import lead_beat
from zone_guard.log import log
from zone_guard.resolve import resolve
from zone_guard.unreadable_input import unreadable_input
from zone_guard.workshop_refusal import workshop_refusal


def _why(name, inp, cwd):
    """The refusal for this tool call, or None."""
    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path, how = inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "", f"{name} of"
        jin = jin_write(path, cwd, how)
        if jin or not path:
            return jin
        p = resolve(path, cwd)
        why = workshop_refusal(p) or docs_files_refusal(p)
        return f"{how} {why}" if why else None
    if name != "Bash":
        return None
    try:
        check_command(inp.get("command", ""), cwd, packages_only=True)
    except Denied as e:
        return str(e)
    return None


def mode_packages(d):
    """Pretool for sessions outside the full lane check. Bash writes (including redirects) and editor writes
    respect workshop and request docs protections. The designer is exempt; the docs seat is exempt for workshop
    files and request SPEC files, not request INTERFACE files. Bash also checks package
    managers, du, df, landing verbs and direct test runners; editors also protect Jin receipts. Beat the lead
    record first and exit 2 with the reason on refusal or unreadable input."""
    lead_beat(d)
    state.AGENT_ID = d.get("agent_id") or ""
    try:
        why = _why(d.get("tool_name"), d.get("tool_input") or {}, d.get("cwd") or os.getcwd())
    except (ValueError, RecursionError) as e:
        why = unreadable_input(e)
    if not why:
        return
    log("block", why)
    print(f"Zone guard: {why.removeprefix(PKG_ROUTE).removeprefix(CCWUJI_ROUTE)}", file=sys.stderr)
    sys.exit(2)
