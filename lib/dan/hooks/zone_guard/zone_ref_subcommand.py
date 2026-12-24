import shlex

from dan.hooks.words.git_globals import git_globals
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS, config_includes, option_aliases
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.zone_ref_config import zone_ref_config
from dan.hooks.zone_guard.zone_ref_shell import zone_ref_shell

GIT_BUILTINS = frozenset("""
add am annotate apply archive backfill bisect blame branch bugreport bundle cat-file check-attr check-ignore
check-mailmap check-ref-format checkout checkout--worker checkout-index cherry cherry-pick clean clone column commit
commit-graph commit-tree config count-objects credential credential-cache credential-cache--daemon credential-store
describe diagnose diff diff-files diff-index diff-pairs diff-tree difftool fast-export fast-import fetch fetch-pack
fmt-merge-msg for-each-ref for-each-repo format-patch format-rev fsck fsck-objects fsmonitor--daemon gc
get-tar-commit-id grep hash-object help history hook index-pack init init-db interpret-trailers last-modified log
ls-files ls-remote ls-tree mailinfo mailsplit maintenance merge merge-base merge-file merge-index merge-ours
merge-recursive merge-recursive-ours merge-recursive-theirs merge-subtree merge-tree mktag mktree multi-pack-index mv
name-rev notes pack-objects pack-redundant pack-refs patch-id pickaxe prune prune-packed pull push range-diff
read-tree rebase receive-pack reflog refs remote remote-ext remote-fd repack replace replay repo rerere reset restore
rev-list rev-parse revert rm send-pack shortlog show show-branch show-index show-ref sparse-checkout stage stash
status stripspace submodule--helper switch symbolic-ref tag unpack-file unpack-objects update-index update-ref
update-server-info upload-archive upload-archive--writer upload-pack url-parse var verify-commit verify-pack
verify-tag version whatchanged worktree write-tree
""".split())



def _record(ctx, words, folder):
    """When the words `words` are a `git config` setting an alias (zone_ref_config): a shell alias is judged by
    zone_ref_shell at `folder`, the alias is recorded in _SET_ON_LINE, and each earlier use of its name (_UNSET_USES)
    is judged again by zone_ref_move with it."""
    alias = zone_ref_config(words[1:]) if words[:1] == ["config"] else None
    if not alias:
        return
    if alias[1].startswith("!"):
        zone_ref_shell(ctx, *alias, folder)
    ctx.state._SET_ON_LINE[alias[0].lower()] = alias[1]
    zone_ref_move = ctx.zone_ref_move
    for use in ctx.state._UNSET_USES.pop(alias[0].lower(), []):
        zone_ref_move(ctx, *use)


def _readable(name, unknown):
    """Refuses (deny) the name `name` about to be looked up as an alias when the shell rewrites it (shell_rewrites:
    `$`, a backtick, a glob, a brace pair or a leading `=`), or when `unknown` lists --config-env options whose value
    the guard cannot read (option_aliases)."""
    if shell_rewrites(name):
        deny(GIT_ROUTE + f"git `{name}`: a subcommand the shell rewrites (`$`, a backtick, a glob, a brace pair or a "
             "leading `=`) cannot be judged; a lane may not run one that could move its zone ref (the guard's "
             "generated-write check reads the request's base from it); write the command with literal words")
    if unknown:
        deny(GIT_ROUTE + f"git `{name}` with {', '.join(f'`{u}`' for u in unknown)}: the variable is not set on "
             "the command (or is set from `$` or a backtick), so the guard cannot read the alias, and a lane may not "
             "move its zone ref (the guard's generated-write check reads the request's base from it); set the config "
             "variable to a literal value on the command")


def _config_words(given):
    """The -c and --config-env options among the global option words `given`, as written (`-c K=V`,
    `--config-env K=VAR`, `--config-env=K=VAR`)."""
    found = []
    for k, word in enumerate(given):
        if word in ("-c", "--config-env") and k + 1 < len(given):
            found += [word, given[k + 1]]
        elif word.startswith("--config-env="):
            found.append(word)
    return found


def _expansion(ctx, name, lookup, folder, args, envs, extra, sources, given):
    key = name.lower()
    if not sources and key in lookup:
        return lookup[key]
    configured = config_alias(ctx, name, folder, args, envs, extra)
    if sources:
        fixed, _ = option_aliases(given + extra, envs, argv_only=True, after_include=True)
        if key in fixed:
            return fixed[key]
    return ctx.state._SET_ON_LINE.get(key, configured)


def _split(name, expansion):
    try:
        return shlex.split(expansion)
    except ValueError:
        deny(GIT_ROUTE + f"git `{name}`: the guard cannot read the alias (its expansion does not split into "
             "words), and a lane may not move its zone ref (the guard's generated-write check reads the request's "
             "base from it); write the alias as literal words")


def _shell(ctx, name, expansion, words, folder):
    command = " ".join([expansion, shlex.join(words[1:])]) if words[1:] else expansion
    zone_ref_shell(ctx, name, command, folder)


def zone_ref_subcommand(ctx, args, folder, aliases, envs):
    start = git_globals(["git", *args], envs)[2] - 1
    given, words, lookup = args[:start], args[start:], dict(aliases)
    unknown, extra = option_aliases(given, envs)[1], []
    sources = config_includes(given, envs) + [key for key in CONFIG_POINTERS if key in envs]
    command = f"git `{words[0]}`" if words else "git"
    seen = set()
    while words and words[0] not in GIT_BUILTINS and words[0].lower() not in seen:
        name = words[0]
        _readable(name, unknown)
        seen.add(name.lower())
        expansion = _expansion(ctx, name, lookup, folder, args, envs, extra, sources, given)
        if not expansion:
            ctx.state._UNSET_USES.setdefault(name.lower(), []).append((args, folder, aliases, envs))
            break
        if expansion.startswith("!"):
            _shell(ctx, name, expansion, words, folder)
            words = []
            break
        expanded = _split(name, expansion)
        start = git_globals(["git", *expanded], envs)[2] - 1
        added, more = option_aliases(expanded[:start], envs, argv_only=True)
        lookup.update(added)
        unknown += more
        sources += config_includes(expanded[:start], {})
        extra += _config_words(expanded[:start])
        words = expanded[start:] + words[1:]
    _record(ctx, words, folder)
    return words, extra, command, sources
