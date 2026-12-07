from zone_guard.ccwuji_verbs import AGENT_VERBS, HELP_FLAGS, READ_VERBS, WRITE_VERBS
from zone_guard.config import CCWUJI_ROUTE
from zone_guard.denied import Denied
from zone_guard.foreign_folder import foreign_folder
from zone_guard.history_ccwuji import history_ccwuji
from zone_guard.lane_session import lane_session
from zone_guard.resolve import resolve
from zone_guard.team_manifest import team_manifest

# ccwuji's global options that take a value (also as --opt=value); --json takes none.
_VALUE_OPTIONS = ("--key", "--actor")


def _verb(args):
    """The first word that is neither an option nor the value of --key or --actor; "" when there is none."""
    i = 0
    while i < len(args):
        if args[i] in _VALUE_OPTIONS:
            i += 2
            continue
        if not args[i].startswith("-"):
            return args[i]
        i += 1
    return ""


def check_ccwuji(args, cwd, folders):
    """On a ccwuji team (`[land] history = "ccwuji"`, history_ccwuji), in a lane session, judge a `ccwuji` command's
    words `args` run from `cwd` (SPEC-branch-flow-v5.5 §11, "What an agent runs"; ccwuji_verbs has the tables). A jj
    team's ccwuji is not judged. Refused: a harness verb (anything not a read or agent verb), which runs through the
    seat's commands (codeteam-land) and the landing script; --actor on a verb that writes (save, absorb, resolve); and,
    when `folders` (zoned and walled lanes), an agent verb in a folder that is not one of the lane's own. ccwuji takes
    no folder argument and acts on the worktree holding cwd, so the folder is cwd; with no cwd the folder rule is
    skipped (the verb and --actor checks still apply). A help flag, a read verb, or no verb at all (usage) passes
    anywhere, with any flags, --actor included.
    Not judged: ccwuji nested in another runner's arguments (the inner_git limit: only a command that starts with ccwuji
    is judged), and git's hooks, which run `ccwuji guard-hook` from git, not as an agent command, so it never reaches
    this check."""
    if not (lane_session() and history_ccwuji(team_manifest())):
        return
    if any(a in HELP_FLAGS for a in args):
        return
    verb = _verb(args)
    if not verb or verb in READ_VERBS:
        return
    if verb not in AGENT_VERBS:
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} is a harness verb: it runs through the seat's commands (codeteam-land) "
                     "and the landing script, not as an agent command")
    if verb in WRITE_VERBS and any(a == "--actor" or a.startswith("--actor=") for a in args):
        raise Denied(CCWUJI_ROUTE + f"ccwuji --actor is refused on a verb that writes ({verb}): Wuji names the request "
                     "as the actor: drop --actor")
    if not folders or cwd is None:
        return
    where = resolve(cwd, cwd)
    if foreign_folder(where):
        raise Denied(CCWUJI_ROUTE + f"ccwuji {verb} in `{where}` (not one of this lane's folders)")
