import os
import subprocess

from git_globals import git_globals
from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny
from zone_guard.option_aliases import ALIAS_KEYS

# The prefix variables that change which config git reads (`git help config`, ENVIRONMENT; `git help git`):
# GIT_CONFIG_COUNT/KEY_n/VALUE_n, GIT_CONFIG_PARAMETERS, GIT_CONFIG_GLOBAL, GIT_CONFIG_SYSTEM, GIT_CONFIG_NOSYSTEM
# (all under GIT_CONFIG), the global file's folders, the repository whose config is read and the common folder
# whose config a linked worktree shares.
_CONFIG_PREFIX = "GIT_CONFIG"
_CONFIG_NAMES = frozenset({"HOME", "XDG_CONFIG_HOME", "GIT_DIR", "GIT_COMMON_DIR"})
# Text the shell expands in an assignment's value before git sees it ($ and ` substitute; ~ is a home folder),
# which the hook reads unexpanded.
_EXPANDED = ("$", "`", "~")


def _blind_words(given):
    """The global option words in `given` that hold `$` or a backtick and can change what an alias runs: a `-c`
    value (`-c K=V` or `-cK=V`) only when its key is one of ALIAS_KEYS or itself holds `$` or a backtick (Orc ruling
    (f): any other key is let through); any other option word whenever it holds one (-C, --git-dir, --work-tree and
    --config-env among them)."""
    blind, k = [], 0
    while k < len(given):
        word = given[k]
        value = given[k + 1] if word == "-c" and k + 1 < len(given) else word[2:] if word.startswith("-c") else None
        k += 2 if word == "-c" else 1
        shell = (value if value is not None else word)
        if not ("$" in shell or "`" in shell):
            continue
        key = value.partition("=")[0] if value is not None else ""
        # A key the shell makes (`-c "$K=..."`) cannot be shown to be outside ALIAS_KEYS, so it counts too.
        if value is None or value.lower().startswith(ALIAS_KEYS) or "$" in key or "`" in key:
            blind.append(shell)
    return blind


def config_alias(name, folder, args, envs, extra):
    """alias.NAME as the git command `args` reads it: `git -C <folder> <its global options> <extra> config --get
    alias.NAME`, its own -C pairs dropped (`folder` already places them), with `envs` (the command's VAR=value prefix
    as check_git was given it) laid over the hook's environment; None when it is not set. `extra` are the -c and
    --config-env options the alias expansions before this lookup carried, which git applies to it too. Refused, since the alias is then one the
    guard cannot read: a config variable in `envs` (GIT_CONFIG*, HOME, XDG_CONFIG_HOME, GIT_DIR, GIT_COMMON_DIR)
    whose value holds `$`, a backtick or `~`; a global option word, or an `extra` word, holding `$` or a backtick
    (_blind_words: a `-c` value only for an alias., include., includeIf. or remote. key); a -C, --git-dir, --work-tree or
    `-c core.worktree` value starting with `~`."""
    folders, trees, start, _, _ = git_globals(["git", *args], envs)
    given = args[:start - 1]
    unknown = sorted(k for k, v in envs.items()
                     if (k.startswith(_CONFIG_PREFIX) or k in _CONFIG_NAMES) and any(c in v for c in _EXPANDED))
    unknown += _blind_words(given + extra) + [v for v in folders + trees if v.startswith("~")]
    if unknown:
        deny(GIT_ROUTE + f"git `{name}` with {', '.join(f'`{u}`' for u in unknown)} set from `$`, a backtick or "
             "`~`: the guard cannot read the alias, and a lane may not move its zone ref (the guard's "
             "generated-write check reads the request's base from it)")
    kept = [w for k, w in enumerate(given) if w != "-C" and (k == 0 or given[k - 1] != "-C")]
    found = subprocess.run(["git", "-C", str(folder), *kept, *extra, "config", "--get", f"alias.{name}"],
                           capture_output=True, text=True, env={**os.environ, **envs})
    return found.stdout.strip() if found.returncode == 0 else None
