import os
import shlex

from zone_guard.find_commands import find_commands
from zone_guard.wrapper_options import wrapper_options
from zone_guard.xargs_command import xargs_command

# Each wrapper's options as wrapper_options reads them: (the letters taking a value, the optional ones, the long
# options with the letter each reads as), from util-linux's flock, ionice and taskset and procps' watch.
_FLOCK = ("wE", "", {"--shared": "s", "--exclusive": "x", "--unlock": "u", "--nonblock": "n", "--nb": "n",
                     "--close": "o", "--no-fork": "F", "--timeout": "w", "--wait": "w", "--conflict-exit-code": "E",
                     "--fcntl": "f", "--verbose": "v", "--help": "h", "--version": "V"})
_WATCH = ("nqs", "d", {"--beep": "b", "--color": "c", "--no-color": "C", "--differences": "d", "--errexit": "e",
                       "--chgexit": "g", "--interval": "n", "--precise": "p", "--equexit": "q", "--no-rerun": "r",
                       "--shotsdir": "s", "--no-title": "t", "--no-wrap": "w", "--exec": "x", "--help": "h",
                       "--version": "v"})
_IONICE = ("cnpPu", "", {"--class": "c", "--classdata": "n", "--pid": "p", "--pgid": "P", "--uid": "u",
                         "--ignore": "t", "--help": "h", "--version": "V"})
_TASKSET = ("", "", {"--all-tasks": "a", "--pid": "p", "--cpu-list": "c", "--help": "h", "--version": "V"})


def _arch(words):
    """macOS arch: its flags (-arm64, -x86_64, -32, -c, ...) and the values of -arch, -d and -e skipped."""
    i = 0
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in ("-arch", "-d", "-e") else 1
    return shlex.join(words[i:])


def _flock(words):
    """flock [options] FILE COMMAND..., or FILE -c LINE (run by a shell, raw); a lone FILE (a descriptor) runs none."""
    i, _ = wrapper_options(words, 0, *_FLOCK)
    rest = words[i + 1:]
    if rest[:1] in (["-c"], ["--command"]):
        return rest[1] if len(rest) > 1 else ""
    return shlex.join(rest)


def _watch(words):
    """watch hands its words, joined by spaces, to `sh -c`; with -x/--exec it runs them as they are."""
    i, opts = wrapper_options(words, 0, *_WATCH)
    return shlex.join(words[i:]) if "x" in opts else " ".join(words[i:])


def _ionice(words):
    """ionice [-c class] [-n level] [-t] COMMAND; with -p, -P or -u the words after are ids and it runs none."""
    i, opts = wrapper_options(words, 0, *_IONICE)
    return "" if opts.keys() & {"p", "P", "u"} else shlex.join(words[i:])


def _taskset(words):
    """taskset [options] MASK COMMAND (the mask a -c list with -c); with -p it runs none."""
    i, opts = wrapper_options(words, 0, *_TASKSET)
    return "" if "p" in opts else shlex.join(words[i + 1:])


_LINES = {"arch": _arch, "flock": _flock, "watch": _watch, "ionice": _ionice, "taskset": _taskset}


def runner_line(words, envs):
    """The shell line the runner in words[0] runs, for strip_prefix's " split": xargs (xargs_command), find's -exec,
    -execdir, -ok and -okdir commands joined with ` ; ` (find_commands, which sets " cwd" in `envs` for the -dir
    ones), and arch, flock, watch, ionice and taskset; "" when the runner runs no command. A words[0] starting with
    `-` is the rest of a find that tokens() split at its `\\;` (no command is named `-exec`), read the same way. None
    when words[0] is no runner, or a find (or its rest) runs no command."""
    base = os.path.basename(words[0])
    if words[0].startswith("-") or base == "find":
        commands = find_commands(words[1:] if base == "find" else words, envs)
        return " ; ".join(map(shlex.join, commands)) if commands else None
    if base == "xargs":
        return shlex.join(xargs_command(words[1:]))
    line = _LINES.get(base)
    return line(words[1:]) if line else None
