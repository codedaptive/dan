import os

# env's short options that take a value (-C dir, -S line, -u name, -P path), attached (-Cdir) or as the next word, and
# the long ones env reads the same way.
_ENV_VALUED = "CSuP"
_ENV_LONG = {"--chdir": "-C", "--split-string": "-S", "--unset": "-u"}


def _chdir(envs, new):
    """env -C: the command's folder under " cwd". Each env starts its command at once, so a relative one is taken
    from an earlier one in the same prefix (env -C /a env -C ../b runs in /b); an absolute one replaces it; one
    holding `$` is never replaced."""
    prev = envs.get(" cwd", "")
    if "$" not in prev:
        envs[" cwd"] = os.path.join(prev, new)


def env_option(opt, words, i, envs):
    """One env option from words[i - 1]; returns the index after its value. -C/--chdir moves the folder the command
    runs in, -S/--split-string carries a command line; both go back to _check_segment under keys no shell variable
    can have. A short option's value is the rest of its word (-Cdir, -iSline, -uNAME), a long one's what follows its
    `=`; without one it is the next word."""
    if opt.startswith("--"):
        long, eq, val = opt.partition("=")
        name = _ENV_LONG.get(long)
    else:       # a cluster: flags up to the first letter that takes a value
        k = next((k for k, c in enumerate(opt[1:], 1) if c in _ENV_VALUED), len(opt))
        name, val = "-" + opt[k:k + 1] if k < len(opt) else None, opt[k + 1:]
        eq = val
    if name is None:
        return i
    if not eq:
        if i >= len(words):
            return i
        val, i = words[i], i + 1
    if name == "-C":
        _chdir(envs, val)
    elif name == "-S":
        envs[" split"] = val
    return i
