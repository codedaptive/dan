from dan.hooks.zone_guard.ccwuji_help import ccwuji_help
from dan.hooks.zone_guard.ccwuji_verb import ccwuji_verb
from dan.hooks.zone_guard.ccwuji_verbs import AGENT_VERBS, READ_VERBS
from dan.hooks.words.config import CCWUJI_ROUTE
from dan.model.errors import Denied
from dan.hooks.zone_guard.foreign_folder import foreign_folder
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.resolve import resolve


def check_ccwuji(ctx, args, cwd, folders):
    """Raises Denied when a lane session's `ccwuji` command, its words `args`, asks for no help and names a verb that is
    neither a read (READ_VERBS) nor an agent verb (AGENT_VERBS), or runs an agent verb in a folder that is not one of
    the lane's (judged when `folders` is true and `cwd` is known). Any other session passes. An --actor on a verb that
    writes is refused before this, in every session, by check_ccwuji_landing."""
    if not lane_session(ctx):
        return
    if ccwuji_help(args):
        return
    verb = ccwuji_verb(args)
    if not verb or verb in READ_VERBS:
        return
    if verb not in AGENT_VERBS:
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} is a harness verb: it runs through the seat's commands (codeteam-land) "
                     "and the landing script, not as an agent command")
    if not folders or cwd is None:
        return
    where = resolve(ctx, cwd, cwd)
    if foreign_folder(ctx, where):
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} in `{where}` (not one of this lane's folders)")
