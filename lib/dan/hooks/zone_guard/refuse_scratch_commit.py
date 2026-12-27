from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.zone_guard.config_entries import config_entries
from dan.hooks.zone_guard.config_includes import config_includes
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.read_config import read_config
from dan.hooks.zone_guard.sets_alias import sets_alias
from dan.hooks.zone_guard.unreadable_config import unreadable_config
from dan.hooks.zone_guard.upstream_push import FORK_KEYS, upstream_push
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS
from dan.paths.program_name import program_name


def _fork_push(ctx, folder, args, i, envs, fork):
    if unreadable_config(ctx, args, envs, []):
        return False
    found = read_config(ctx, folder, args, envs, [], ["-z", "--get-regexp", FORK_KEYS])
    if found.returncode > 1:
        return False
    return upstream_push(args[i + 1:], fork, config_entries(found))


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
        deny(GIT_ROUTE + f"git `{sub}` with a -C, --git-dir, --work-tree, GIT_DIR, GIT_WORK_TREE, GIT_COMMON_DIR, "
             "GIT_OBJECT_DIRECTORY or GIT_INDEX_FILE the shell rewrites (a brace pair, a glob, `$` or a backtick), on "
             "a repository in the lane's scratchpad or ledger: the guard cannot read the alias (ruling R-1: no commit "
             "or push from there); run the git commands the alias stands for by name")


def _follow(ctx, args, i, sub, folder, aliases, envs, readable):
    """Refuse commits, pushes and shell aliases anywhere in the chain."""
    def lookup(name, extra):
        if readable:
            return config_alias(ctx, name, folder, args, envs, extra)
        return _unread_alias(name)

    unknown, includes = option_aliases(args[:i], envs)[1], config_includes(args[:i], envs)
    previous = None
    for words in alias_chain([sub], aliases, envs, lookup, unknown, includes):
        unread = includes + [entry.option for entry in unknown if sets_alias(entry.key, words[0])]
        if words[0] not in GIT_BUILTINS and unread:
            deny(GIT_ROUTE + f"git `{words[0]}` with {', '.join(f'`{u}`' for u in unread)}, in a repository in the "
                 "lane's scratchpad or ledger: the guard cannot read the alias (ruling R-1: no commit or push from "
                 "there); run git without redirected config")
        if words[0] in ("commit", "push"):
            deny(GIT_ROUTE + f"git {args[i]} from a repository in the lane's scratchpad or ledger (ruling R-1: "
                 "work reaches exchange only from the lane's worktree, through push-up); move the work to your request "
                 f"folder and use {program_name('codeteam-land')} join")
        if previous is not None and words[0].startswith("!"):
            deny(GIT_ROUTE + f"git alias `{previous}` runs a shell command in a repository in the lane's scratchpad or "
                 "ledger (ruling R-1: no commit or push from there); move the work to your request folder")
        previous = words[0]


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
        _follow(ctx, args, i, sub, folder, aliases, envs, readable)
