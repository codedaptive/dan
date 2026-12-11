import json
import sys

from zone_guard.active import active
from zone_guard.config import ORC_ZONE, PKG_ROUTE
from zone_guard.lane_session import lane_session
from zone_guard.log import log
from zone_guard.mode_context import mode_context
from zone_guard.mode_packages import mode_packages
from zone_guard.mode_pretool import mode_pretool
from zone_guard.mode_start import mode_start
from zone_guard.mode_stop import mode_stop
from zone_guard.mode_subagent import mode_subagent
from zone_guard.mode_subagent_stop import mode_subagent_stop
from zone_guard.orc_only import orc_only
from zone_guard.staff_session import staff_session
from zone_guard.unreadable_input import unreadable_input
from zone_guard.walls import walls


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    # walls() already builds lane_rule() (team.json, zone-docs.json, the manifest TOML, cached in
    # state._WALLS) for every "." lane session, so orc_only() adds no reads. ORC_ZONE (the
    # orchestrator's session) reads only the environment and gets the full pretool hook. In pretool,
    # a designer or Kong session (staff_session, not ORC_ZONE) and an unwalled "." lane session on a
    # manifest without orchestrator_owns get the package-manager and du/df checks, the refusal of ccwuji's landing
    # verbs to all but the integrator (check_ccwuji_landing), the refusal of a direct test runner (tests_via_jin_refusal), the ccjin receipt refusal and the refusal of a tool write
    # to a workshop file (the manifest's workshop_files) to all but the designer alone (mode_packages); a session
    # codeteam did not start gets nothing.
    watched = (active() or (walls() and mode in ("pretool", "subagent"))
               or ((orc_only() or ORC_ZONE) and mode == "pretool")
               or (lane_session() and mode in ("context", "stop", "start", "subagent-stop"))
               or (staff_session() and mode in ("context", "stop", "start")))
    packages_only = not watched and mode == "pretool" and (staff_session() or lane_session())
    if not (watched or packages_only):
        return
    # Malformed input is read as empty. Input nested past json's recursion limit is refused in pretool, where
    # mode_pretool and mode_packages refuse a call they cannot read; raised on, zone-guard.py would let it run.
    try:
        d = json.load(sys.stdin)
    except ValueError:
        d = {}
    except RecursionError as e:
        if mode != "pretool":
            raise
        why = unreadable_input(e)
        log("block", why)
        print(f"Zone guard: {why.removeprefix(PKG_ROUTE)}", file=sys.stderr)
        sys.exit(2)
    {"pretool": mode_packages if packages_only else mode_pretool, "context": mode_context, "stop": mode_stop,
     "start": mode_start, "subagent": mode_subagent, "subagent-stop": mode_subagent_stop}.get(mode, lambda _: None)(d)
