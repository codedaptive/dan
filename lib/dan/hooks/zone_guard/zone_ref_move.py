import shlex

from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.zone_guard.config_set import config_set
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.remote_config_move import remote_config_move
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
    """The key `git config` (with the words `rest`) sets, when the setting moves a zone ref (remote_config_move): a
    remote's fetch or push refspec onto one, remote.<name>.mirror true or push.default matching, judged when it is
    set since the hook judges each part of `git config ... && git fetch` before any of it runs, when the fetch reads
    no such config yet. An alias is judged when it is set too, for `git config alias.zz ... && git zz`: one that is
    not a shell alias as the command `git <its words>` (a shell alias is judged by zone_ref_subcommand, at `folder`),
    and refused (deny) when shlex cannot split its value into words, since the guard cannot read what it would run.
    None otherwise."""
    setting = config_set(rest)
    if setting is None:
        return None
    key, value = setting
    if remote_config_move(key, value):
        return key
    if not key.lower().startswith("alias.") or value.startswith("!"):
        return None
    try:
        words = shlex.split(value)
    except ValueError:
        deny(GIT_ROUTE + f"git config `{key}`: the guard cannot read the alias (its value does not split into words), "
             "and a lane may not move its zone ref (the guard's generated-write check reads the request's base from it)")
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
# The commands that send or fetch refs (zone_ref_remote), which also read the config the command reads.
_REMOTES = ("push", "send-pack", "fetch", "pull")


def zone_ref_move(ctx, args, folder, aliases, envs):
    """Refuses (deny) the git command `args` (the words after `git`) in a lane session when it moves, deletes or
    repoints a zone ref (zone_ref): git_changes reads a request's base from refs/heads/zone/<x>, so a lane that
    moved it could hide its own commits from that check. The subcommand comes through its aliases
    (zone_ref_subcommand: the command's `-c alias.NAME=VALUE`, else git's config at `folder` read with the command's
    global options and under `envs`, the VAR=value prefix check_git was given; a non-builtin subcommand is refused
    when its alias is unreadable: a prefix config variable holding `$`, a backtick or `~`, a global option word
    holding `$` or a backtick (a `-c` value only for an alias., include., includeIf. or remote. key), or a -C,
    --git-dir, --work-tree or `-c core.worktree` value starting with `~`; one holding `$` or a backtick itself is
    refused too). Refused: update-ref on a zone ref, symbolic-ref naming one, branch -f/-d/-D/-m/-M/-c/-C on one,
    checkout -B, switch -C and worktree add -B onto one, and what zone_ref_remote finds: a push or send-pack refspec
    or --delete naming one (every name a refspec when --repo gives the remote), push --all, --branches or --mirror,
    a push with no refspec whose config pushes onto one or every branch (remote.<name>.push, remote.<name>.mirror
    true, push.default matching), a send-pack naming no ref, a fetch or pull refspec or --refmap value whose `:`
    destination is one, and a fetch or pull, or a `git remote update` or `git remote prune` (zone_ref_git_remote:
    update fetches, prune deletes what a fetch refspec maps), while any remote.<name>.fetch has such a destination
    (git updates those refs beside the ones named), the config read as the command reads it
    (configured_remote_move: its folder, global options, `-c` values, prefix and the -c options its alias
    expansions carried), and refused when that config is set from `$`, a backtick or `~` (unreadable_config:
    `GIT_CONFIG_GLOBAL="$F"`, `-c include.path="$F"`, `--git-dir="$D"`). A glob destination that can match one
    counts (zone_ref). Refused too: git receive-pack and git fast-import (each reads its ref updates from stdin), git
    filter-branch in any form (it rewrites the branches it names, zone/* among them, and its filters run lines), a
    git replay that updates refs (zone_ref_replay), a git history that rewrites branches (zone_ref_history),
    `git remote add --mirror` and a `git remote add -f` whose fetch map has a zone destination (zone_ref_remote_add),
    a `git remote` subcommand the shell rewrites (zone_ref_git_remote), git http-fetch with -w or --stdin
    (zone_ref_http_fetch: -w writes a ref under refs/), a shell alias whose text names one and may run git
    (zone_ref_shell), and `git config` setting an alias that would do any of these or whose value shlex cannot
    split, or a remote.<name>.fetch or .push onto one, remote.<name>.mirror true or push.default matching
    (_config_set), and an alias in the subcommand's chain whose expansion shlex cannot split (zone_ref_subcommand). Refused too: a command line
    the git command runs from its own words (rebase -x, bisect run, difftool -x, submodule foreach, grep -O, archive
    --exec, the transport programs such as fetch --upload-pack and push --receive-pack, send-email's --to-cmd,
    --cc-cmd, --header-cmd, --sendmail-cmd and a full-path --smtp-server, instaweb --httpd, web--browse --browser)
    that the guard's own check_command refuses, and a git for-each-repo whose git command moves one or reads config
    the guard cannot see (zone_ref_runs). A ref word in those places
    that the shell rewrites is refused the same way, its ref unknown (zone_ref): one shell_rewrites names (`$`, a
    backtick, a leading `=`, a brace pair holding `,` or `..`, so git's own `HEAD@{1}` is read as git reads it),
    git's refspec globs `*`, `?` and `[` aside, which zone_ref matches as git does, and a destination starting with
    `~`. update-ref --stdin, fetch --stdin and send-pack --stdin are refused whatever refs they name: the hook
    cannot read them. Returns without refusing otherwise.

    Not refused (named limits): moves of a checked-out zone branch (reset, commit, merge, rebase, pull's merge while
    HEAD is zone/<x>, history --update-refs=head), a bare `git push` with HEAD on zone/<x>, git replace, git
    rebase --update-refs (and the rebase.updateRefs config), refs moved by make
    recipes or scripts the hook does not see, an alias run after `cd` to a folder from a variable, which is looked
    up in the lane's worktree (SWT) instead of the folder git will run in, an alias or remote config from an
    `export`ed variable or a config file written earlier, read only as the hook's own environment and the
    repository's config show it, and an alias from the prefix of an outer command (`env -C`, `sudo -D`, `bash -c`,
    `eval`), which check_command does not pass to check_tool, and so not to check_git (its _check_segment passes
    only the command's own prefix). Nor are the commands git runs from config (core.pager, core.sshCommand,
    diff.external, a difftool's or mergetool's cmd) or from rebase -i's todo list as edited. An upstream-prs fork commit or push
    separately refuses program keys such as core.sshCommand and diff.external from the command or the clone's
    local config. A forward move is refused like any other: git has no forward-only guard to lean on."""
    words, extra = zone_ref_subcommand(ctx, args, folder, aliases, envs)
    sub = words[0] if words else None
    where = (folder, args, envs, extra)
    zone_ref_runs(ctx, sub, words[1:], folder, aliases, envs)
    if sub == "config":
        word = _config_set(ctx, words[1:], folder, aliases, envs)
    elif sub == "remote":
        word = zone_ref_git_remote(ctx, words[1:], where)
    elif sub in _REMOTES:
        word = zone_ref_remote(ctx, sub, words[1:], where)
    else:
        word = _CHECKS[sub](words[1:]) if sub in _CHECKS else None
    if word is not None:
        deny(GIT_ROUTE + f"git {words[0]} on `{word}`: a lane may not move its zone ref "
             "(the guard's generated-write check reads the request's base from it)")
