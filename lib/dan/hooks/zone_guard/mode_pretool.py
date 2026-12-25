from dan.hooks.zone_guard.ask_orc import ask_orc
from dan.hooks.words.config import CCWUJI_ROUTE, GIT_ROUTE, LANE_ROUTE, PKG_ROUTE, RUN_ROUTE, TEST_ROUTE
from dan.hooks.zone_guard.decide import decide
from dan.hooks.zone_guard.lead_beat import lead_beat
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.proving_route import proving_route
from dan.hooks.zone_guard.walls import walls


def _outside_walls(ctx, why):
    """The refusal why of a write (LANE_ROUTE) or a run (RUN_ROUTE) outside the lane's walls, and what to do instead."""
    where = "in another lane's folder" if walls(ctx) else f"outside zone `{ctx.ZONE}`"
    if why.startswith(RUN_ROUTE):
        return (f"{why.removeprefix(RUN_ROUTE)} is {where} ({ctx.LANE} lane). Build and test only inside your walls; "
                f"run tests through `{proving_route(ctx)}`.")
    why = why.removeprefix(LANE_ROUTE)
    change = f"A change there goes to {ctx.ORC} as a NOTE naming the file and what it needs."
    if orc_only(ctx):
        return (f"{why} belongs to the orchestrator ({ctx.ORC}): the team manifest's orchestrator_owns names it "
                f"({ctx.LANE} lane). {change}")
    return f"{why} is {where} ({ctx.LANE} lane). {change}"


def _refusal_text(ctx, why):
    """The text printed for the refusal why, by its route; ends with ask_orc's sentence when it has one."""
    ask = ask_orc(ctx, ctx.state.ASK)
    tail = f" {ask}" if ask else ""
    if why.startswith(TEST_ROUTE):
        return (f"Test guard ({ctx.LANE} lane): {why[len(TEST_ROUTE):]}. Never re-run a test to be sure: "
                f"a record that matches is the answer (`make zone-test-status`).{tail}")
    if why.startswith(CCWUJI_ROUTE):
        return f"Zone guard: {why[len(CCWUJI_ROUTE):]}{tail}"
    if why.startswith(PKG_ROUTE):
        return f"Zone guard: {why[len(PKG_ROUTE):]}{tail}"
    if why.startswith(GIT_ROUTE):
        return f"Zone guard: {why[len(GIT_ROUTE):]}{tail}"
    if ctx.ORC_ZONE or not why.startswith((LANE_ROUTE, RUN_ROUTE)):
        return f"Zone guard: {why.removeprefix(LANE_ROUTE).removeprefix(RUN_ROUTE)}{tail}"
    return f"Zone guard: {_outside_walls(ctx, why)}{tail}"


def mode_pretool(ctx, d):
    lead_beat(ctx, d)
    ctx.state.AGENT_ID = d.get("agent_id") or ""
    ctx.state.AGENT_TYPE = d.get("agent_type") or ""
    why = decide(ctx, d.get("tool_name", ""), d.get("tool_input", {}) or {}, d.get("cwd") or ctx.cwd)
    if not why and d.get("tool_name") == "Bash":
        from dan.hooks.zone_guard.shell_writes_record import shell_writes_record
        fault = shell_writes_record(ctx, d)
        why = fault and PKG_ROUTE + fault
    if not why:
        return
    log(ctx, "block", why)
    print(_refusal_text(ctx, why), file=ctx.stderr)
    raise SystemExit(2)
