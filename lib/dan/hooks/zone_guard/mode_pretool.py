from dan.hooks.zone_guard.ask_orc import ask_orc
from dan.hooks.words.config import CCWUJI_ROUTE, CREW_ROUTE, GIT_ROUTE, OWNER_ROUTE, PKG_ROUTE, TEST_ROUTE
from dan.hooks.zone_guard.call_paths import call_paths
from dan.hooks.zone_guard.decide import decide
from dan.hooks.zone_guard.lead_beat import lead_beat
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.orc_only import orc_only
from dan.hooks.zone_guard.owner_words import NO_LANE_OWNS, ORCHESTRATOR_OWNS
from dan.hooks.zone_guard.rule_text import rule_text
from dan.hooks.zone_guard.walls import walls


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
    if why.startswith(CREW_ROUTE):
        return f"Zone guard: {why[len(CREW_ROUTE):]}{tail}"
    if ctx.ORC_ZONE:
        return f"Zone guard: {why}{tail}"
    return _lane_text(ctx, why) + tail


def _lane_text(ctx, why):
    note = f"A change there goes to {ctx.ORC} as a NOTE naming the file and what it needs."
    if orc_only(ctx):
        return (f"Zone guard: {why} belongs to the orchestrator ({ctx.ORC}): the team manifest's "
                f"orchestrator_owns names it ({ctx.LANE} lane). {note}")
    if why.startswith(OWNER_ROUTE):
        reason = why[len(OWNER_ROUTE):]
        if ORCHESTRATOR_OWNS in reason or reason.endswith(NO_LANE_OWNS):
            return f"Zone guard: {reason}. {note}"
        return f"Zone guard: {reason}. " + rule_text(ctx)
    if walls(ctx):
        return f"Zone guard: {why} is in another lane's folder. " + rule_text(ctx)
    return f"Zone guard: {why} is outside zone `{ctx.ZONE}` ({ctx.LANE} lane). " + rule_text(ctx)


def mode_pretool(ctx, d):
    lead_beat(ctx, d)
    ctx.state.AGENT_ID = d.get("agent_id") or ""
    ctx.state.AGENT_TYPE = d.get("agent_type") or ""
    ctx.state.CALL_PATHS = call_paths(d)
    why = decide(ctx, d.get("tool_name", ""), d.get("tool_input", {}) or {}, d.get("cwd") or ctx.cwd)
    if not why:
        if d.get("tool_name") == "Bash":
            from dan.hooks.zone_guard.shell_writes_record import shell_writes_record
            shell_writes_record(ctx, d)
        return
    log(ctx, "block", why)
    print(_refusal_text(ctx, why), file=ctx.stderr)
    raise SystemExit(2)
