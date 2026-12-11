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
    """pretool for a codeteam session the full check leaves alone (a designer, Kong, an unwalled whole-repo lane
    without orchestrator_owns): a Bash command's package managers, du and df, ccwuji's landing verbs and a direct test runner are judged
    (check_package_manager, check_disk_space, tests_via_jin_refusal, check_ccwuji_landing, which reads state.AGENT_ID, set here from the
    input as mode_pretool sets it), and an Edit, Write, MultiEdit or NotebookEdit under a ccjin team's
    validation/jin/ is refused (jin_write), and one to a workshop file (the manifest's workshop_files) in every
    session but the designer's and the docs seat's (workshop_refusal), and one to a SPEC or INTERFACE file in a request
    folder in every session but the docs seat's and the designer's (docs_files_refusal). A refusal, or an input the
    checks cannot read (unreadable_input), is printed and exits 2 as mode_pretool prints one, with its PKG_ROUTE or
    CCWUJI_ROUTE stripped. Other tools pass. Every call first beats the lead record of the request folder it works in,
    refused or not (lead_beat; it needs a team root)."""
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
