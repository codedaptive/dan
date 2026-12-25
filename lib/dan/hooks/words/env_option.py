import os

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.long_option import long_option
from dan.hooks.words.shell_value import shell_value

# env's short options that take a value (-C dir, -S line, -u name, -P path, GNU's -a argv0), attached (-Cdir) or as
# the next word, and the long ones env reads the same way.
_ENV_VALUED = "CSuPa"
_ENV_LONG = {"--chdir": "-C", "--split-string": "-S", "--unset": "-u", "--argv0": "-a"}
# Every long option GNU env has (coreutils' env.c), which _long_name resolves a prefix against; the signal ones take
# only an attached `=value`.
_ENV_LONG_ALL = (*_ENV_LONG, "--ignore-environment", "--null", "--debug", "--help", "--version",
                 "--default-signal", "--ignore-signal", "--block-signal", "--list-signal-handling")


def _long_name(long):
    """The short option the long option `long` reads as (None for one taking no value), given whole or as a unique
    prefix (--chd is --chdir), as env's getopt_long reads it. One that is no env option, or a prefix of several, is
    refused: the guard cannot tell which word is the command (env itself refuses to run then)."""
    full = long_option(long, _ENV_LONG_ALL)
    if full is None:
        deny(PKG_ROUTE + f"env `{long}` is not one of env's long options, or is a prefix of more than one, so the "
             "guard cannot tell which word is the command; write the option out")
    return _ENV_LONG.get(full)


def _chdir(envs, new):
    """env -C: the command's folder under " cwd". Each env starts its command at once, so a relative one is taken
    from an earlier one in the same prefix (env -C /a env -C ../b runs in /b); an absolute one replaces it; one
    shell_value cannot read is never replaced (an escaped dollar is a literal `$`)."""
    prev = envs.get(" cwd", "")
    if shell_value(prev, {}) is not None:
        envs[" cwd"] = os.path.join(prev, new)


def env_option(opt, words, i, envs):
    """One env option from words[i - 1]; returns the index after its value. -C/--chdir moves the folder the command
    runs in, -S/--split-string carries a command line; both go back to _check_segment under keys no shell variable
    can have. A short option's value is the rest of its word (-Cdir, -iSline, -uNAME), a long one's (_long_name)
    what follows its `=`; without one it is the next word. `--` is skipped as an option with no value."""
    if opt == "--":
        return i
    if opt.startswith("--"):
        long, eq, val = opt.partition("=")
        name = _long_name(long)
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
