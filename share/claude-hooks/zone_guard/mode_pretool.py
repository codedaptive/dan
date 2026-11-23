import os
import sys

from zone_guard import state
from zone_guard.config import GIT_ROUTE, JJ_ROUTE, LANE, ORC, ORC_ZONE, PKG_ROUTE, TEST_ROUTE, ZONE
from zone_guard.decide import decide
from zone_guard.log import log
from zone_guard.orc_only import orc_only
from zone_guard.rule_text import rule_text
from zone_guard.walls import walls


def mode_pretool(d):
    state.AGENT_ID = d.get("agent_id") or ""
    why = decide(d.get("tool_name", ""), d.get("tool_input", {}) or {}, d.get("cwd") or os.getcwd())
    if why and why.startswith(TEST_ROUTE):
        log("block", why)
        print(f"Test guard ({LANE} lane): {why[len(TEST_ROUTE):]}. Never re-run a test to be sure: "
              "a record that matches is the answer (`make zone-test-status`).", file=sys.stderr)
        sys.exit(2)
    if why and why.startswith(JJ_ROUTE):
        log("block", why)
        print(f"Zone guard: {why[len(JJ_ROUTE):]}", file=sys.stderr)
        sys.exit(2)
    if why and why.startswith(PKG_ROUTE):
        log("block", why)
        print(f"Zone guard: {why[len(PKG_ROUTE):]}", file=sys.stderr)
        sys.exit(2)
    if why and why.startswith(GIT_ROUTE):
        log("block", why)
        print(f"Zone guard: {why[len(GIT_ROUTE):]}", file=sys.stderr)
        sys.exit(2)
    if why:
        log("block", why)
        if ORC_ZONE:   # why carries orc_package_refusal's reason and the lane (D587)
            print(f"Zone guard: {why}", file=sys.stderr)
            sys.exit(2)
        if orc_only():
            print(f"Zone guard: {why} belongs to the orchestrator ({ORC}): the team manifest's "
                  f"orchestrator_owns names it ({LANE} lane). A change there goes to {ORC} as a NOTE "
                  "naming the file and what it needs.", file=sys.stderr)
            sys.exit(2)
        where = "in another lane's folder" if walls() else f"outside zone `{ZONE}`"
        print(f"Zone guard: {why} is {where} ({LANE} lane). " + rule_text(), file=sys.stderr)
        sys.exit(2)
