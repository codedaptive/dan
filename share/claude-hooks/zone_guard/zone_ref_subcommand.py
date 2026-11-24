import shlex

from git_globals import git_globals
from zone_guard.config import GIT_ROUTE
from zone_guard.config_alias import config_alias
from zone_guard.deny import deny
from zone_guard.option_aliases import option_aliases
from zone_guard.zone_ref_config import zone_ref_config
from zone_guard.zone_ref_shell import zone_ref_shell

# git's builtins (`git --list-cmds=builtins`, git 2.56): git runs a builtin before it looks for an alias of the
# same name, so a builtin's name is never resolved as an alias (and costs no `git config` call).
_BUILTINS = frozenset("""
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

# The aliases `git config alias.NAME VALUE` set earlier on the command line, NAME lower-cased: the hook judges the
# whole line before any of it runs, so `git config alias.zz update-ref && git zz ...` finds no alias in git's config
# yet. One hook process judges one Bash command, so the table holds that command's settings only.
_SET_ON_LINE = {}


def _readable(name, unknown):
    """Refuses (deny) the name `name` about to be looked up as an alias when the shell makes it (`$` or a backtick),
    or when `unknown` lists --config-env options whose value the guard cannot read (option_aliases)."""
    if "$" in name or "`" in name:   # the shell makes the subcommand: the guard cannot know what runs
        deny(GIT_ROUTE + f"git `{name}`: a subcommand set from `$` or a backtick cannot be judged; a lane may not "
             "run one that could move its zone ref (the guard's generated-write check reads the request's base "
             "from it when the Mortar record has no `base`)")
    if unknown:
        deny(GIT_ROUTE + f"git `{name}` with {', '.join(f'`{u}`' for u in unknown)}: the variable is not set on "
             "the command (or is set from `$` or a backtick), so the guard cannot read the alias, and a lane may not "
             "move its zone ref (the guard's generated-write check reads the request's base from it when the "
             "Mortar record has no `base`)")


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


def _expansion(name, lookup, folder, args, envs, extra):
    """The alias `name` expands to: from `lookup`, else one set earlier on the line (_SET_ON_LINE), else git's
    config with the expansions' config options `extra` (config_alias); config_alias is asked for the line's aliases too, so that it refuses one it cannot read
    there (a `-C "$D"` may name another repository)."""
    if name.lower() in lookup:
        return lookup[name.lower()]
    configured = config_alias(name, folder, args, envs, extra)
    return _SET_ON_LINE.get(name.lower(), configured)


def zone_ref_subcommand(args, folder, aliases, envs):
    """The words of the git command `args` (the words after `git`) from its subcommand on, with aliases expanded,
    and the -c and --config-env options those expansions carried (git applies them to the command it runs too):
    a name that is not a builtin is looked up in `aliases` (the command's own `-c alias.NAME=VALUE` and
    `--config-env alias.NAME=VAR`, NAME lower-cased) and those an earlier expansion's own global options add
    (option_aliases; git applies them before its next lookup), then among the aliases `git config` set earlier on
    the same line, then in git's config as the command reads it at `folder`, with every -c and --config-env the
    expansions carried (config_alias), until a builtin or a name
    with no alias is left; the expansion's words, after any global options it carries, replace the name. An
    expansion's -C, --git-dir or --work-tree is not followed: git refuses to run such an alias (`fatal: alias 'a'
    changes environment variables`, git 2.56). A name met twice in one chain is an alias loop, which git refuses to
    run: the words are returned as they are then. A `git config` setting an alias is recorded for later parts of the
    line (zone_ref_config), a shell alias judged there by zone_ref_shell at `folder`. The words are empty when there
    is no subcommand or the alias runs a shell command (`!`), whose text, followed by the call-time arguments as git
    hands them to the shell, goes to zone_ref_shell, judged as run at `folder`. Refused before a lookup: a name
    holding `$` or a backtick (the shell makes it, so the hook cannot know what runs), and a --config-env for an
    alias., include., includeIf. or remote. key whose variable the command's prefix does not
    set (or sets from `$` or a backtick). A limit: an unquoted `$` in a global option's value (`-c user.name=$X`, `-C $D`) may word-split into extra
    words, the subcommand among them, and the guard cannot tell it from a quoted one, so it reads the value as one
    word (Orc ruling (f) keeps `-c user.name=$X` allowed).
    `envs` is the VAR=value prefix check_tool hands check_git: the prefix of an outer command (`env -C`, `sudo -D`,
    `bash -c`, `eval`) does not reach it (check_command's _check_segment), so an alias from such a prefix is not read."""
    start = git_globals(["git", *args], envs)[2] - 1
    words, lookup = args[start:], dict(aliases)
    unknown, extra = option_aliases(args[:start], envs)[1], []
    seen = set()
    while words and words[0] not in _BUILTINS and words[0].lower() not in seen:
        name = words[0]
        _readable(name, unknown)
        seen.add(name.lower())
        expansion = _expansion(name, lookup, folder, args, envs, extra)
        if not expansion:
            break
        if expansion.startswith("!"):
            zone_ref_shell(name, " ".join([expansion, shlex.join(words[1:])]) if words[1:] else expansion, folder)
            return [], extra
        try:
            expanded = shlex.split(expansion)
        except ValueError:
            break
        start = git_globals(["git", *expanded], envs)[2] - 1
        added, more = option_aliases(expanded[:start], envs)
        lookup.update(added)
        unknown += more
        extra += _config_words(expanded[:start])
        words = expanded[start:] + words[1:]
    if words[:1] == ["config"] and (alias := zone_ref_config(words[1:])):
        if alias[1].startswith("!"):
            zone_ref_shell(*alias, folder)
        _SET_ON_LINE[alias[0].lower()] = alias[1]
    return words, extra
