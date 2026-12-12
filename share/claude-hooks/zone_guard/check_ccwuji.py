from zone_guard.ccwuji_verb import ccwuji_verb
from zone_guard.ccwuji_verbs import AGENT_VERBS, HELP_FLAGS, READ_VERBS, WRITE_VERBS
from zone_guard.config import CCWUJI_ROUTE
from zone_guard.denied import Denied
from zone_guard.foreign_folder import foreign_folder
from zone_guard.lane_session import lane_session
from zone_guard.resolve import resolve
from zone_guard.worktree_root import worktree_root
from zone_guard.wuji_kind import wuji_kind


def _refuse_actor(verb, args, cwd) -> bool:
    if verb not in WRITE_VERBS or not any(a == "--actor" or a.startswith("--actor=") for a in args):
        return False
    if verb != "resolve" or cwd is None:
        return True
    root = worktree_root(resolve(cwd, cwd))
    record = wuji_kind(root) if root is not None else None
    return record is None or record[0] != "zone"


def check_ccwuji(args, cwd, folders):
    if not lane_session():
        return
    if any(a in HELP_FLAGS for a in args):
        return
    verb = ccwuji_verb(args)
    if not verb or verb in READ_VERBS:
        return
    if verb not in AGENT_VERBS:
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} is a harness verb: it runs through the seat's commands (codeteam-land) "
                     "and the landing script, not as an agent command")
    if _refuse_actor(verb, args, cwd):
        raise Denied(CCWUJI_ROUTE + f"ccwuji --actor is refused on a verb that writes ({verb}): Wuji names the request "
                     "as the actor: drop --actor")
    if not folders or cwd is None:
        return
    where = resolve(cwd, cwd)
    if foreign_folder(where):
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} in `{where}` (not one of this lane's folders)")
