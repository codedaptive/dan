import shlex

from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny
from zone_guard.zone_ref import zone_ref
from zone_guard.zone_ref_branch import zone_ref_branch
from zone_guard.zone_ref_config import zone_ref_config
from zone_guard.zone_ref_force_create import zone_ref_force_create
from zone_guard.zone_ref_remote import zone_ref_remote
from zone_guard.zone_ref_shell import zone_ref_shell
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


def _alias_set(rest, folder, aliases, envs):
    """`git config` (with the words `rest`) setting an alias, judged when it is set: the hook judges each part of
    `git config alias.zz ... && git zz` before any of it runs, when `git zz` names no alias yet. A shell alias goes
    to zone_ref_shell; any other is judged as the command `git <its words>`."""
    alias = zone_ref_config(rest)
    if alias is None:
        return
    name, value = alias
    if value.startswith("!"):
        zone_ref_shell(name, value)
        return
    try:
        words = shlex.split(value)
    except ValueError:
        return
    zone_ref_move(words, folder, aliases, envs)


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


def zone_ref_move(args, folder, aliases, envs):
    """Refuses (deny) the git command `args` (the words after `git`) in a lane session when it moves, deletes or
    repoints a zone ref (zone_ref): git_changes reads a request's base from refs/heads/zone/<x>, so a lane that
    moved it could hide its own commits from that check. The subcommand comes through its aliases
    (zone_ref_subcommand: the command's `-c alias.NAME=VALUE`, else git's config at `folder` read with the command's
    global options and under `envs`, the VAR=value prefix check_git was given; a non-builtin subcommand is refused
    when its alias is unreadable: a prefix config variable holding `$`, a backtick or `~`, a global option word
    holding `$` or a backtick (a `-c` value only for an alias., include., includeIf. or remote. key), or a -C, --git-dir, --work-tree or `-c core.worktree` value starting with `~`; one
    holding `$` or a backtick itself is refused too). Refused: update-ref on a zone ref, symbolic-ref naming one,
    branch -f/-d/-D/-m/-M/-c/-C on one, checkout -B, switch -C and worktree add -B onto one, a push refspec or
    --delete naming one, a fetch refspec whose `:` destination is one (a glob destination that can match one
    counts: zone_ref), a shell alias whose text names one and may run git (zone_ref_shell), and `git config` setting an alias that would do any of
    these. A ref word in those places that the shell expands (`$`, a backtick, a leading `~`: zone_ref) is refused
    the same way, its ref unknown. update-ref --stdin and fetch --stdin are refused whatever refs they name: the
    hook cannot read them. Returns without refusing otherwise.

    Not refused (named limits): moves of a checked-out zone branch (reset, commit, merge, rebase, pull while HEAD
    is zone/<x>), a bare `git push` with HEAD on zone/<x>, git replace, git filter-branch, git fast-import,
    git rebase --update-refs (and the rebase.updateRefs config), refs moved by make recipes or scripts the hook does
    not see, an alias run after `cd` to a folder from a variable, which is looked up in the lane's worktree (SWT)
    instead of the folder git will run in, an alias from an `export`ed variable or a config file written earlier, read only
    as the hook's own environment and the repository's config show it, and an alias from the prefix of an outer
    command (`env -C`, `sudo -D`, `bash -c`, `eval`), which check_command does not pass to check_tool, and so not to check_git (its
    _check_segment passes only the command's own prefix). Nor does the prefix reach jj's bookmark check: `JJ_CONFIG=<file> jj ...` is judged without it (check_tool). A
    forward move is refused like any other: git has no forward-only guard to lean on."""
    words = zone_ref_subcommand(args, folder, aliases, envs)
    if words[:1] == ["config"]:
        _alias_set(words[1:], folder, aliases, envs)
        return
    check = _CHECKS.get(words[0]) if words else None
    word = check(words[1:]) if check else None
    if word is not None:
        deny(GIT_ROUTE + f"git {words[0]} on `{word}`: a lane may not move its zone ref "
             "(the guard's generated-write check reads the request's base from it)")
