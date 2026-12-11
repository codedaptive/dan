import os

# The flags of npm, pnpm, yarn, bun and corepack that take a value, as the next word or after `=`: the word after one
# is its value, never the subcommand (`yarn --registry URL global add` runs `yarn global`). npm's and npx's -w
# (--workspace) takes one too; pnpm's -w is --workspace-root, which takes none.
_VALUE_FLAGS = frozenset((
    "--dir", "-C", "--prefix", "--cwd", "--workspace", "--filter", "-F", "--install-directory", "--location",
    "--registry", "--cache", "--cache-folder", "--modules-folder", "--global-folder", "--userconfig", "--loglevel",
    "--network-timeout", "--mutex", "--otp", "--tag",
))
_NPM_VALUE_FLAGS = _VALUE_FLAGS | {"-w"}
# Flags known to take no value: the word after one is not a value, so it may be the subcommand. Any other flag
# without `=` may take the next word as its value.
_BOOLEAN_FLAGS = frozenset((
    "--silent", "--json", "--frozen-lockfile", "--verbose", "--prefer-offline", "--offline", "--pure-lockfile",
    "--non-interactive", "--no-progress", "--ignore-scripts", "--production", "--dev", "-D", "-E", "-T", "-W",
))


def _is_flag(w):
    return w.startswith("-") and w != "-"


def package_words(words):
    """A package manager's words read up to a bare `--`, as (sub, values, flags, early): `sub` its subcommand (the
    first word that is neither a flag nor a value-taking flag's value; "" when none), `values` the (flag, value)
    pairs of the value-taking flags in order, `flags` its other flags as written, and `early` the plain words seen
    until the subcommand is certain. A value-taking flag followed by a flag has no value; that next word is read as a
    flag. A word right after a flag this reader does not know may be that flag's value, so the subcommand is certain
    only at a plain word that does not follow one; `early` holds every plain word up to and including that one."""
    value_flags = _NPM_VALUE_FLAGS if os.path.basename(words[0]) in ("npm", "npx") else _VALUE_FLAGS
    sub, values, flags, early = "", [], [], []
    pending, maybe_value, certain = None, False, False
    for w in words[1:]:
        if w == "--":
            break
        if pending and not _is_flag(w):
            values.append((pending, w))
            pending = None
            continue
        pending, follows_unknown, maybe_value = None, maybe_value, False
        flag, eq, value = w.partition("=")
        if flag in value_flags:
            if eq:
                values.append((flag, value))
            else:
                pending = flag
        elif _is_flag(w):
            flags.append(w)
            maybe_value = not eq and flag not in _BOOLEAN_FLAGS
        else:
            sub = sub or w
            if not certain:
                early.append(w)
                certain = not follows_unknown
    return sub, values, flags, early
