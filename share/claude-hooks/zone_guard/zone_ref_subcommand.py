import os
import shlex
import subprocess

from git_globals import git_globals
from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny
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

# The prefix variables that change which config git reads (`git help config`, ENVIRONMENT; `git help git`):
# GIT_CONFIG_COUNT/KEY_n/VALUE_n, GIT_CONFIG_PARAMETERS, GIT_CONFIG_GLOBAL, GIT_CONFIG_SYSTEM, GIT_CONFIG_NOSYSTEM
# (all under GIT_CONFIG), the global file's folders, the repository whose config is read and the common folder
# whose config a linked worktree shares.
_CONFIG_PREFIX = "GIT_CONFIG"
_CONFIG_NAMES = frozenset({"HOME", "XDG_CONFIG_HOME", "GIT_DIR", "GIT_COMMON_DIR"})
# Text the shell expands in an assignment's value before git sees it ($ and ` substitute; ~ is a home folder),
# which the hook reads unexpanded.
_EXPANDED = ("$", "`", "~")


# The `-c` keys whose value says what an alias runs or which config is read (Orc ruling (f), #14847/#14848):
# include.* and includeIf.* pull in a file; the ruling names remote.* as well. A `-c` of any other key (its name
# free of `$` and a backtick) is let through.
_ALIAS_KEYS = ("alias.", "include.", "includeif.", "remote.")


def _blind_words(given):
    """The global option words in `given` that hold `$` or a backtick and can change what an alias runs: a `-c`
    value (`-c K=V` or `-cK=V`) only when its key is one of _ALIAS_KEYS or itself holds `$` or a backtick; any other option word whenever it holds
    one (-C, --git-dir and --work-tree among them)."""
    blind, k = [], 0
    while k < len(given):
        word = given[k]
        value = given[k + 1] if word == "-c" and k + 1 < len(given) else word[2:] if word.startswith("-c") else None
        k += 2 if word == "-c" else 1
        shell = (value if value is not None else word)
        if not ("$" in shell or "`" in shell):
            continue
        key = value.partition("=")[0] if value is not None else ""
        # A key the shell makes (`-c "$K=..."`) cannot be shown to be outside _ALIAS_KEYS, so it counts too.
        if value is None or value.lower().startswith(_ALIAS_KEYS) or "$" in key or "`" in key:
            blind.append(shell)
    return blind


def _config_alias(name, folder, args, envs):
    """alias.NAME as the git command `args` reads it: `git -C <folder> <its global options> config --get alias.NAME`,
    its own -C pairs dropped (`folder` already places them), with `envs` (the command's VAR=value prefix as check_git
    was given it) laid over the hook's environment; None when it is not set. Refused, since the alias is then one the
    guard cannot read: a config variable in `envs` (GIT_CONFIG*, HOME, XDG_CONFIG_HOME, GIT_DIR, GIT_COMMON_DIR)
    whose value holds `$`, a backtick or `~`; a global option word holding `$` or a backtick (_blind_words: a `-c`
    value only for an alias., include., includeIf. or remote. key); a -C, --git-dir, --work-tree or `-c core.worktree` value starting with `~`."""
    folders, trees, start, _, _ = git_globals(["git", *args], envs)
    given = args[:start - 1]
    unknown = sorted(k for k, v in envs.items()
                     if (k.startswith(_CONFIG_PREFIX) or k in _CONFIG_NAMES) and any(c in v for c in _EXPANDED))
    unknown += _blind_words(given) + [v for v in folders + trees if v.startswith("~")]
    if unknown:
        deny(GIT_ROUTE + f"git `{name}` with {', '.join(f'`{u}`' for u in unknown)} set from `$`, a backtick or "
             "`~`: the guard cannot read the alias, and a lane may not move its zone ref (the guard's "
             "generated-write check reads the request's base from it)")
    kept = [w for k, w in enumerate(given) if w != "-C" and (k == 0 or given[k - 1] != "-C")]
    found = subprocess.run(["git", "-C", str(folder), *kept, "config", "--get", f"alias.{name}"],
                           capture_output=True, text=True, env={**os.environ, **envs})
    return found.stdout.strip() if found.returncode == 0 else None


def zone_ref_subcommand(args, folder, aliases, envs):
    """The words of the git command `args` (the words after `git`) from its subcommand on, with aliases expanded:
    a name that is not a builtin is looked up in `aliases` (the command's own `-c alias.NAME=VALUE`, NAME
    lower-cased) and then in git's config as the command reads it at `folder` (_config_alias), until a builtin or
    a name with no alias is left; the expansion's words, after any global options it carries, replace the name. A
    name met twice in one chain is an alias loop, which git refuses to run: the words are returned as they are then.
    Empty when there is no subcommand or the alias runs a shell command (`!`); a shell alias whose text names a zone ref and may
    run git is refused (zone_ref_shell), and so is a subcommand word (or alias expansion word) holding `$` or a backtick:
    the shell makes it, so the hook cannot know what runs.
    `envs` is the VAR=value prefix check_tool hands check_git: the prefix of an outer command (`env -C`, `sudo -D`,
    `bash -c`, `eval`) does not reach it (check_command's _check_segment), so an alias from such a prefix is not read."""
    words = args[git_globals(["git", *args], envs)[2] - 1:]
    seen = set()
    while words and words[0] not in _BUILTINS and words[0].lower() not in seen:
        name = words[0]
        if "$" in name or "`" in name:   # the shell makes the subcommand: the guard cannot know what runs
            deny(GIT_ROUTE + f"git `{name}`: a subcommand set from `$` or a backtick cannot be judged; a lane may not "
                 "run one that could move its zone ref (the guard's generated-write check reads the request's base "
                 "from it)")
        seen.add(name.lower())
        expansion = aliases.get(name.lower())
        if expansion is None:
            expansion = _config_alias(name, folder, args, envs)
        if not expansion:
            break
        if expansion.startswith("!"):
            zone_ref_shell(name, expansion)
            return []
        try:
            expanded = shlex.split(expansion)
        except ValueError:
            break
        words = expanded[git_globals(["git", *expanded], envs)[2] - 1:] + words[1:]
    return words
