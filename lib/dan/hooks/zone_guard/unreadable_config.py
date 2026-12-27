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


def _unreadable_folder(ctx, word, envs):
    return word.startswith("~") and (
        quoted_tilde(ctx, word) or unplaced_word(word) or "HOME" in envs or "HOME" in ctx.state.ASSIGNED
    )


def unreadable_config(ctx, args: list[str], envs: dict[str, str], extra: list[str]) -> list[str]:
    folders, trees, start, _, _ = git_globals(["git", *args], envs)
    unknown = sorted(k for k, v in envs.items()
                     if (k.startswith(_CONFIG_PREFIX) or k in _CONFIG_NAMES) and any(c in v for c in _EXPANDED))
    given = args[:start - 1] + extra
    unknown += _blind_words(given) + [unread.option for unread in option_aliases(given, envs)[1]]
    unknown += [v for v in folders if _unreadable_folder(ctx, v, envs)]
    return unknown + [v for v in trees if v.startswith("~")]
