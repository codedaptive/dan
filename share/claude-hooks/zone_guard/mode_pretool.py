import os
import sys

from zone_guard import state
from zone_guard.ask_orc import ask_orc
from zone_guard.config import CCWUJI_ROUTE, GIT_ROUTE, LANE, ORC, ORC_ZONE, PKG_ROUTE, TEST_ROUTE, ZONE
from zone_guard.decide import decide
from zone_guard.lead_beat import lead_beat
from zone_guard.log import log
from zone_guard.orc_only import orc_only
from zone_guard.rule_text import rule_text
from zone_guard.shell_writes_record import shell_writes_record
from zone_guard.walls import walls


def _refusal_text(why):
    """The text printed for the refusal why, by its route; ends with ask_orc's sentence when it has one."""
    ask = ask_orc(state.ASK)
    tail = f" {ask}" if ask else ""   # a path outside the repository's worktrees: how to get it on the allow list
    if why.startswith(TEST_ROUTE):
        return (f"Test guard ({LANE} lane): {why[len(TEST_ROUTE):]}. Never re-run a test to be sure: "
                f"a record that matches is the answer (`make zone-test-status`).{tail}")
    if why.startswith(CCWUJI_ROUTE):
        return f"Zone guard: {why[len(CCWUJI_ROUTE):]}{tail}"
    if why.startswith(PKG_ROUTE):
        return f"Zone guard: {why[len(PKG_ROUTE):]}{tail}"
    if why.startswith(GIT_ROUTE):   # a zone ref move (zone_ref_move): its own text, not "outside zone"
        return f"Zone guard: {why[len(GIT_ROUTE):]}{tail}"
    if ORC_ZONE:   # why carries orc_package_refusal's reason and the lane (D587)
        return f"Zone guard: {why}{tail}"
    if orc_only():
        return (f"Zone guard: {why} belongs to the orchestrator ({ORC}): the team manifest's "
                f"orchestrator_owns names it ({LANE} lane). A change there goes to {ORC} as a NOTE "
                f"naming the file and what it needs.{tail}")
    where = "in another lane's folder" if walls() else f"outside zone `{ZONE}`"
    return f"Zone guard: {why} is {where} ({LANE} lane). " + rule_text() + tail


def mode_pretool(d):
    lead_beat(d)   # first, so a refused call beats too
    state.AGENT_ID = d.get("agent_id") or ""
    why = decide(d.get("tool_name", ""), d.get("tool_input", {}) or {}, d.get("cwd") or os.getcwd())
    if not why:
        shell_writes_record(d)   # a Bash call in a request folder: its writes are checked after it runs (mode_context)
        return
    log("block", why)
    print(_refusal_text(why), file=sys.stderr)
    sys.exit(2)
