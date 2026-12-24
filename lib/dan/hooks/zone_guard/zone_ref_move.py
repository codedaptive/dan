import shlex

from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.zone_guard.config_set import config_set
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.remote_config_move import remote_config_move
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.zone_ref import zone_ref
from dan.hooks.zone_guard.zone_ref_branch import zone_ref_branch
from dan.hooks.zone_guard.zone_ref_force_create import zone_ref_force_create
from dan.hooks.zone_guard.zone_ref_git_remote import zone_ref_git_remote
from dan.hooks.zone_guard.zone_ref_history import zone_ref_history
from dan.hooks.zone_guard.zone_ref_http_fetch import zone_ref_http_fetch
from dan.hooks.zone_guard.zone_ref_remote import zone_ref_remote
from dan.hooks.zone_guard.zone_ref_replay import zone_ref_replay
from dan.hooks.zone_guard.zone_ref_runs import zone_ref_runs
from dan.hooks.zone_guard.zone_ref_subcommand import zone_ref_subcommand
from dan.hooks.zone_guard.zone_ref_words import zone_ref_words
from dan.model.errors import Denied
from dan.paths.program_name import program_name


def _named(rest, longs, first_only):
    """update-ref and symbolic-ref (with their long option names `longs`): the first word that is not an option or
    -m's value and is a zone ref, looking only at the first such word when `first_only` (update-ref's ref; its other
    words are values it only reads); update-ref --stdin reads its refs where the hook cannot see them, so it is
    returned as the word refused."""
    opts, names = zone_ref_words(rest, "m", longs)
    if ("--stdin", None) in opts:
        return "--stdin"
    return next((name for name in (names[:1] if first_only else names) if zone_ref(name)), None)


def _config_set(ctx, rest, folder, aliases, envs):
    setting = config_set(rest)
    if setting is None:
        return None
    key, value = setting
    if remote_config_move(key, value):
        return setting
    if not key.lower().startswith("alias.") or value.startswith("!"):
        return None
    try:
        words = shlex.split(value)
    except ValueError:
        deny(GIT_ROUTE + f"git config `{key}`: the guard cannot read the alias (its value does not split into words), "
             "and a lane may not move its zone ref (the guard's generated-write check reads the request's base from "
             "it); write the alias as literal words")
    zone_ref_move(ctx, words, folder, aliases, envs)
    return None


_CHECKS = {
    "update-ref": lambda rest: _named(rest, "no-deref deref stdin create-reflog batch-updates", True),
    "symbolic-ref": lambda rest: _named(rest, "quiet delete short recurse", False),
    "branch": zone_ref_branch,
    "checkout": lambda rest: zone_ref_force_create("checkout", rest),
    "switch": lambda rest: zone_ref_force_create("switch", rest),
    "worktree": lambda rest: zone_ref_force_create("worktree", rest),
    "receive-pack": lambda rest: "its ref updates, read from stdin",
    "fast-import": lambda rest: "its ref updates, read from stdin",
    "filter-branch": lambda rest: "the branches it rewrites, with lines its filters run",
    "replay": zone_ref_replay,
    "history": zone_ref_history,
    "http-fetch": zone_ref_http_fetch,
}
_REMOTES = ("push", "send-pack", "fetch", "pull")


def _check_refs(ctx, args, folder, aliases, envs, words, extra):
    sub = words[0] if words else None
    where = (folder, args, envs, extra)
    zone_ref_runs(ctx, sub, words[1:], folder, aliases, envs)
    key = None
    if sub == "config":
        key, word = _config_set(ctx, words[1:], folder, aliases, envs) or (None, None)
    elif sub == "remote":
        word = zone_ref_git_remote(ctx, words[1:], where)
    elif sub in _REMOTES:
        word = zone_ref_remote(ctx, sub, words[1:], where)
    else:
        word = _CHECKS[sub](words[1:]) if sub in _CHECKS else None
    if word is not None:
        route = GIT_ROUTE + f"git {words[0]} on "
        name = word.removeprefix("+").rpartition(":")[2].lower()
        if (name.removeprefix("refs/heads/").removeprefix("heads/").startswith("prior-")
                and not shell_rewrites(word) and "[" not in name):
            deny(route + f"`{word}`: The prior line is frozen. Only creator or the orchestrator may run a hotfix "
                 "on it with Bob's approval; ask creator or the orchestrator for one.")
        deny(route + f"`{key or word}`: a lane may not move its zone ref "
             "(the guard's generated-write check reads the request's base from it); move your work with "
             f"{program_name('codeteam-land')} join")


def zone_ref_move(ctx, args, folder, aliases, envs):
    words, extra, command, sources = zone_ref_subcommand(ctx, args, folder, aliases, envs)
    origin = f"{command} with {', '.join(f'`{source}`' for source in sources)}" if sources else None
    try:
        _check_refs(ctx, args, folder, aliases, envs, words, extra)
    except Denied as error:
        if origin:
            raise Denied(f"{error} (from {origin})", error.ask) from None
        raise
    if origin:
        deny(GIT_ROUTE + f"{origin}: a lane may not point git at a config file of its own "
             "(a config pointer or an include on the line): that config can move its zone ref "
             "(the guard's generated-write check reads the request's base from it); run git without redirected config")
