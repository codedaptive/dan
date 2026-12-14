import json

from dan.hooks.zone_guard.active import active
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.staff_session import staff_session
from dan.hooks.zone_guard.unreadable_input import unreadable_input
from dan.hooks.zone_guard.walls import walls


def main(ctx, mode):
    # walls() already builds lane_rule() (team.json, zone-docs.json, the manifest TOML, cached in
    # ctx.state._WALLS) for every "." lane session, so orc_only() adds no reads. ORC_ZONE (the
    # orchestrator's session) reads only the environment and gets the full pretool hook. In pretool,
    # a designer or Kong session (staff_session, not ORC_ZONE) and an unwalled "." lane session on a
    # manifest without orchestrator_owns get the package-manager and du/df checks, the refusal of ccwuji's landing
    # verbs to all but the integrator (check_ccwuji_landing), the refusal of a direct test runner (tests_via_jin_refusal), the ccjin receipt refusal and the refusal of a tool write
    # to a workshop file (the manifest's workshop_files) to all but the designer alone (mode_packages); a session
    # codeteam did not start gets nothing.
    watched = (active(ctx) or (walls(ctx) and mode in ("pretool", "subagent"))
               or ((orc_only(ctx) or ctx.ORC_ZONE) and mode == "pretool")
               or (lane_session(ctx) and mode in ("context", "stop", "start", "subagent-stop"))
               or (staff_session(ctx) and mode in ("context", "stop", "start")))
    packages_only = not watched and mode == "pretool" and (staff_session(ctx) or lane_session(ctx))
    if not (watched or packages_only):
        return
    # Malformed input is read as empty. Input nested past json's recursion limit is refused in pretool, where
    # mode_pretool and mode_packages refuse a call they cannot read; raised on, zone-guard.py would let it run.
    try:
        d = json.load(ctx.stdin)
    except ValueError:
        d = {}
    except RecursionError as e:
        if mode != "pretool":
            raise
        why = unreadable_input(e)
        log(ctx, "block", why)
        print(f"Zone guard: {why.removeprefix(PKG_ROUTE)}", file=ctx.stderr)
        raise SystemExit(2)
    if mode == "pretool":
        if packages_only:
            from dan.hooks.zone_guard.mode_packages import mode_packages
            mode_packages(ctx, d)
        else:
            from dan.hooks.zone_guard.mode_pretool import mode_pretool
            mode_pretool(ctx, d)
    elif mode == "context":
        from dan.hooks.zone_guard.mode_context import mode_context
        mode_context(ctx, d)
    elif mode == "stop":
        from dan.hooks.zone_guard.mode_stop import mode_stop
        mode_stop(ctx, d)
    elif mode == "start":
        from dan.hooks.zone_guard.mode_start import mode_start
        mode_start(ctx, d)
    elif mode == "subagent":
        from dan.hooks.zone_guard.mode_subagent import mode_subagent
        mode_subagent(ctx, d)
    elif mode == "subagent-stop":
        from dan.hooks.zone_guard.mode_subagent_stop import mode_subagent_stop
        mode_subagent_stop(ctx, d)
