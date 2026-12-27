from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.option_aliases import ALIAS_KEYS, option_aliases
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.unplaced_word import unplaced_word

_CONFIG_PREFIX = "GIT_CONFIG"
_CONFIG_NAMES = frozenset({"HOME", "XDG_CONFIG_HOME", "GIT_DIR", "GIT_COMMON_DIR"})
_EXPANDED = ("$", "`", "~")


def _blind_words(given):
    """The global option words in `given` that hold `$` or a backtick and can change what config git reads: a `-c`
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


def unreadable_config(ctx, args: list[str], envs: dict[str, str], extra: list[str]) -> list[str]:
    """The words that make the config the git command `args` (the words after `git`) reads one the guard cannot read,
    sorted prefix variables first; empty when it can read it. `envs` is the command's VAR=value prefix and `extra`
    the -c and --config-env options alias expansions carried, which git applies too. Unreadable: a config variable in
    `envs` (GIT_CONFIG*, HOME, XDG_CONFIG_HOME, GIT_DIR, GIT_COMMON_DIR) whose value holds `$`, a backtick or `~`; a
    global option word, or an `extra` word, holding `$` or a backtick (_blind_words: a `-c` value only for an
    alias., include., includeIf. or remote. key); a --config-env for one of those keys whose variable `envs` does not
    set, or sets from `$` or a backtick (option_aliases); a -C value that is a quoted `~` word, or a `~` word the
    guard cannot place (unplaced_word: `~user`, `~+`, `~-`, `~N`, or a `~/` word holding `$`, a backtick, a glob or
    a brace); a --git-dir, --work-tree or `-c core.worktree` value starting with `~`."""
    folders, trees, start, _, _ = git_globals(["git", *args], envs)
    unknown = sorted(k for k, v in envs.items()
                     if (k.startswith(_CONFIG_PREFIX) or k in _CONFIG_NAMES) and any(c in v for c in _EXPANDED))
    given = args[:start - 1] + extra
    unknown += _blind_words(given) + [unread.option for unread in option_aliases(given, envs)[1]]
    unknown += [v for v in folders if quoted_tilde(ctx, v) or v[:2] == "~" or v.startswith("~") and not v.startswith("~/")]
    return unknown + [v for v in trees if v.startswith("~")]
