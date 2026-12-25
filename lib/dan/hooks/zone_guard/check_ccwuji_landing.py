"""Refuses ccwuji's moving verbs to every session, lane or staff, and its landing verbs to every session but the
integrator's (SPEC-branch-flow-v5.5 §8, "What an agent runs"; the charter's always-true 4: only the integrator runs
land and publish)."""
from dan.hooks.zone_guard.ccwuji_verbs import (AGENT_VERBS, HELP_FLAGS, LANDING_VERBS, STAFF_READ_PAIRS,
                                               STAFF_READ_VERBS)
from dan.hooks.zone_guard.ccwuji_words import ccwuji_words
from dan.hooks.words.config import CCWUJI_ROUTE
from dan.model.errors import Denied
from dan.hooks.zone_guard.integrator_session import integrator_session


def check_ccwuji_landing(ctx, args: list[str]) -> None:
    """Raises Denied when the `ccwuji` command's words `args`, with no help flag, name a verb that is neither an agent
    verb (AGENT_VERBS) nor a staff read (STAFF_READ_VERBS, STAFF_READ_PAIRS), or put an unknown option before the verb.
    The one exception is a landing verb (LANDING_VERBS) run by the integrator's session itself: a subagent
    (ctx.state.AGENT_ID set) of any session is refused, since the step is the session's. Judged in full pretool and
    packages_only alike (check_command); a lane's narrower reads are check_ccwuji's."""
    words = ccwuji_words(args)
    if not words or any(a in HELP_FLAGS for a in args):
        return
    verb = words[0]
    if verb in LANDING_VERBS:
        if integrator_session(ctx) and not ctx.state.AGENT_ID:
            return
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} is the integrator's step: it runs through codeteam-land")
    if verb in AGENT_VERBS | STAFF_READ_VERBS or (verb, *ccwuji_words(words[1:])[:1]) in STAFF_READ_PAIRS:
        return
    if verb.startswith("-"):
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} is not a global option the guard knows, so it cannot read the verb: "
                     "drop it; a verb that moves a branch, a folder or a record runs only through codeteam-land")
    raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} moves a branch, a folder or a record: it runs only through "
                 "codeteam-land")
