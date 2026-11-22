# The flags of npm, pnpm, yarn, bun and corepack that take a value, as the next word or after `=`: the word after one
# is its value, never the subcommand (`yarn --registry URL global add` runs `yarn global`).
_VALUE_FLAGS = frozenset((
    "--dir", "-C", "--prefix", "--cwd", "--workspace", "-w", "--filter", "-F", "--install-directory", "--location",
    "--registry", "--cache", "--cache-folder", "--modules-folder", "--global-folder", "--userconfig", "--loglevel",
    "--network-timeout", "--mutex", "--otp", "--tag",
))


def package_words(words):
    """A package manager's words read up to a bare `--`, as (sub, values, flags, early): `sub` its subcommand (the
    first word that is neither a flag nor a value-taking flag's value; "" when none), `values` the (flag, value)
    pairs of the value-taking flags in order, `flags` its other flags as written, and `early` the plain words seen
    until the subcommand is certain. A word right after a flag this reader does not know may be that flag's value,
    so the subcommand is certain only at a plain word that does not follow one; `early` holds every plain word up to
    and including that one."""
    sub, values, flags, early = "", [], [], []
    pending, maybe_value, certain = None, False, False
    for w in words[1:]:
        if w == "--":
            break
        follows_unknown, maybe_value = maybe_value, False
        flag, eq, value = w.partition("=")
        if pending:
            values.append((pending, w))
            pending = None
        elif flag in _VALUE_FLAGS:
            if eq:
                values.append((flag, value))
            else:
                pending = flag
        elif w.startswith("-") and w != "-":
            flags.append(w)
            maybe_value = not eq
        else:
            sub = sub or w
            if not certain:
                early.append(w)
                certain = not follows_unknown
    return sub, values, flags, early
