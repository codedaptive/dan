import shlex

from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.read_config import read_config
from dan.hooks.zone_guard.unreadable_config import unreadable_config
from dan.hooks.zone_guard.upstream_push import FORK_KEYS, upstream_push
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS


def _fork_push(ctx, folder, args, i, envs, fork):
    if unreadable_config(args, envs, []):
        return False
    found = read_config(ctx, folder, args, envs, [], ["-z", "--get-regexp", FORK_KEYS])
    if found.returncode > 1:
        return False
    entries = []
    for entry in filter(None, found.text().split("\0")):
        key, eq, value = entry.partition("\n")
        entries.append((key, value if eq else None))
    return upstream_push(args[i + 1:], fork, entries)


def _set_alias(rest, aliases):
    """The alias name a `git config alias.NAME VALUE` (its words after `config`, `rest`) sets, recorded in `aliases`;
    None when it sets no alias. The hook sees `git config alias.ci commit && git ci` before the config exists, so the
    alias is refused where it is set. The upstream-prs allowance covers only a literal commit or push."""
    for j, key in enumerate(rest):
        if key.lower().startswith("alias.") and j + 1 < len(rest):
            aliases[key[6:].lower()] = rest[j + 1]
            return key[6:]
    return None


def _unread_alias(sub):
    """Refuses (deny) the name `sub` unless it is one of git's builtins (GIT_BUILTINS), which git runs before it looks
    for an alias: with a folder word the shell rewrites, the guard cannot read the config the alias would come from."""
    if sub not in GIT_BUILTINS:
        deny(f"git `{sub}` with a -C, --git-dir, --work-tree, GIT_DIR, GIT_WORK_TREE, GIT_COMMON_DIR, "
             "GIT_OBJECT_DIRECTORY or GIT_INDEX_FILE the shell rewrites (a brace pair, a glob, `$` or a backtick), on "
             "a repository in the lane's scratchpad or ledger: the guard cannot read the alias (ruling R-1: no commit "
             "or push from there)")


def _follow(ctx, args, i, sub, folder, aliases, envs, readable):
    """Refuses (deny) `sub` when it is commit or push, or an alias chain that reaches one or runs a shell command (`!`),
    as git runs the command `args` in `folder`: each name looked up in `aliases`, else, when `readable`, in git's
    config as the command reads it (config_alias, with the -c options and other global options the expansions before
    it carried); when not, a name that is not a builtin is refused unread (_unread_alias). The next name is the
    expansion's subcommand past its own global options, whose -c aliases join `aliases`. Five lookups at most: an
    alias may name another alias."""
    extra = []
    for _ in range(5):
        if sub in ("commit", "push"):
            deny(f"git {args[i]} from a repository in the lane's scratchpad or ledger (ruling R-1: "
                 "work reaches exchange only from the lane's worktree, through push-up)")
        if sub.lower() in aliases:
            exp = aliases[sub.lower()]
        elif readable:
            exp = config_alias(ctx, sub, folder, args, envs, extra)
        else:
            return _unread_alias(sub)
        if not exp:
            return
        if exp.startswith("!"):
            deny(f"git alias `{sub}` runs a shell command in a repository in the lane's scratchpad or "
                 "ledger (ruling R-1: no commit or push from there)")
        try:
            expanded = shlex.split(exp)
        except ValueError:
            return
        start = git_globals(["git", *expanded], envs)[2] - 1
        if start >= len(expanded):
            return
        aliases.update(option_aliases(expanded[:start], envs)[0])
        extra += expanded[:start]
        sub = expanded[start]


def refuse_scratch_commit(ctx, args, i, runs_in, aliases, envs, readable, fork: dict | None) -> None:
    sub = args[i]
    if fork and sub == "commit":
        return
    if fork and sub == "push" and all(_fork_push(ctx, folder, args, i, envs, fork) for folder in runs_in):
        return
    if sub == "config":
        sub = _set_alias(args[i + 1:], aliases)
        if sub is None:
            return
    for folder in runs_in:
        _follow(ctx, args, i, sub, folder, dict(aliases), envs, readable)
