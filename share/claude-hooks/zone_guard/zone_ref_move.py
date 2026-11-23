from zone_guard.deny import deny
from zone_guard.zone_ref import zone_ref
from zone_guard.zone_ref_branch import zone_ref_branch
from zone_guard.zone_ref_force_create import zone_ref_force_create
from zone_guard.zone_ref_remote import zone_ref_remote
from zone_guard.zone_ref_subcommand import zone_ref_subcommand
from zone_guard.zone_ref_words import zone_ref_words


def _named(rest, longs, first_only):
    """update-ref and symbolic-ref (with their long option names `longs`): the first word that is not an option or
    -m's value and is a zone ref, looking only at the first such word when `first_only` (update-ref's ref; its other
    words are values it only reads); update-ref --stdin reads its refs where the hook cannot see them, so it is
    returned as the word refused."""
    opts, names = zone_ref_words(rest, "m", longs)
    if ("--stdin", None) in opts:
        return "--stdin"
    return next((name for name in (names[:1] if first_only else names) if zone_ref(name)), None)


_CHECKS = {
    "update-ref": lambda rest: _named(rest, "no-deref deref stdin create-reflog batch-updates", True),
    "symbolic-ref": lambda rest: _named(rest, "quiet delete short recurse", False),
    "branch": zone_ref_branch,
    "checkout": lambda rest: zone_ref_force_create("checkout", rest),
    "switch": lambda rest: zone_ref_force_create("switch", rest),
    "worktree": lambda rest: zone_ref_force_create("worktree", rest),
    "push": lambda rest: zone_ref_remote("push", rest),
    "fetch": lambda rest: zone_ref_remote("fetch", rest),
}


def zone_ref_move(args, folder, aliases):
    """Refuses (deny) the git command `args` (the words after `git`) in a lane session when it moves, deletes or
    repoints a zone ref (zone_ref): git_changes reads a request's base from refs/heads/zone/<x>, so a lane that
    moved it could hide its own commits from that check. The subcommand comes through its aliases
    (zone_ref_subcommand: the command's `-c alias.NAME=VALUE`, else the repository at `folder`). Refused:
    update-ref (and its --stdin) on a zone ref, symbolic-ref naming one, branch -f/-d/-D/-m/-M/-c/-C on one,
    checkout -B, switch -C and worktree add -B onto one, a push refspec or --delete naming one, a fetch refspec
    whose `:` destination is one, fetch --stdin, and a shell alias whose text names one. Returns without refusing otherwise.

    Not refused (named limits): moves of a checked-out zone branch (reset, commit, merge, rebase, pull while HEAD
    is zone/<x>), a bare `git push` with HEAD on zone/<x>, git replace, and refs moved by make recipes or scripts
    the hook does not see. A forward move is refused like any other: git has no forward-only guard to lean on."""
    words = zone_ref_subcommand(args, folder, aliases)
    check = _CHECKS.get(words[0]) if words else None
    word = check(words[1:]) if check else None
    if word is not None:
        deny(f"git {words[0]} on `{word}`: a lane may not move its zone ref "
             "(the guard's generated-write check reads the request's base from it)")
