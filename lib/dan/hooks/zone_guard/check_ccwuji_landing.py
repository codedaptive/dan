"""Refuses ccwuji's landing verbs to every session but the integrator's (SPEC-branch-flow-v5.5 §11; the charter's
always-true 4: only the integrator runs land and publish)."""
from dan.hooks.zone_guard.ccwuji_verb import ccwuji_verb
from dan.hooks.zone_guard.ccwuji_verbs import HELP_FLAGS, LANDING_VERBS
from dan.hooks.words.config import CCWUJI_ROUTE
from dan.model.errors import Denied
from dan.hooks.zone_guard.seat_agent import seat_agent
from dan.paths.program_name import program_name


def check_ccwuji_landing(ctx, args: list[str]) -> None:
    """Raises Denied when the `ccwuji` command's words `args` name a landing verb (LANDING_VERBS) with no help flag,
    unless the integrator's session itself runs it: a subagent (ctx.state.AGENT_ID set) of any session is refused, since
    the step is the session's. Judged in full pretool and packages_only alike (check_command)."""
    verb = ccwuji_verb(args)
    if verb not in LANDING_VERBS or any(a in HELP_FLAGS for a in args):
        return
    if seat_agent(ctx) == "integration-builder" and not ctx.state.AGENT_ID:
        return
    raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} is the integrator's step: it runs through {program_name('codeteam-land')}")
