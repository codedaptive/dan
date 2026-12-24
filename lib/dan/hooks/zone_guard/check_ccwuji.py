from dan.hooks.zone_guard.ccwuji_verb import ccwuji_verb
from dan.hooks.zone_guard.ccwuji_verbs import AGENT_VERBS, HELP_FLAGS, READ_VERBS, WRITE_VERBS
from dan.hooks.words.config import CCWUJI_ROUTE
from dan.model.errors import Denied
from dan.hooks.zone_guard.foreign_folder import foreign_folder
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_kind import wuji_kind
from dan.paths.program_name import program_name


def _refuse_actor(ctx, verb, args, cwd) -> bool:
    if verb not in WRITE_VERBS or not any(a == "--actor" or a.startswith("--actor=") for a in args):
        return False
    if verb != "resolve" or cwd is None:
        return True
    root = worktree_root(ctx, resolve(ctx, cwd, cwd))
    record = wuji_kind(ctx, root) if root is not None else None
    return record is None or record[0] != "zone"


def check_ccwuji(ctx, args, cwd, folders):
    if not lane_session(ctx):
        return
    if any(a in HELP_FLAGS for a in args):
        return
    verb = ccwuji_verb(args)
    if not verb or verb in READ_VERBS:
        return
    if verb not in AGENT_VERBS:
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} is a harness verb: it runs through the seat's commands ({program_name('codeteam-land')}) "
                     "and the landing script, not as an agent command")
    if _refuse_actor(ctx, verb, args, cwd):
        raise Denied(CCWUJI_ROUTE + f"ccwuji --actor is refused on a verb that writes ({verb}): Wuji names the request "
                     "as the actor: drop --actor")
    if not folders or cwd is None:
        return
    where = resolve(ctx, cwd, cwd)
    if foreign_folder(ctx, where):
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} in `{where}` (not one of this lane's folders); "
                     "run it in one of your lane's folders")
