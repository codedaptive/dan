import os
import shlex

from dan.hooks.words.file_runner import file_runner
from dan.hooks.words.find_commands import find_commands
from dan.hooks.words.long_option import long_option
from dan.hooks.words.process_lines import PROCESS_LINES
from dan.hooks.words.runner_command import runner_command
from dan.hooks.words.shell_lines import SHELL_LINES
from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.words.wrapper_tables import WRAPPER_TABLES
from dan.hooks.words.xargs_command import xargs_command

# Each wrapper's options as wrapper_options reads them: (the letters taking a value, the optional ones, the long
# options with the letter each reads as), from util-linux's flock, ionice and taskset and procps' watch; flock's
# as file_runner takes them: no optional letters, its -c taking a value added there, and -e (-x's other name).
# An option a table does not name makes the line unknown (runner_command).
_FLOCK = ("wE", {"--command": "c", "--shared": "s", "--exclusive": "x", "--unlock": "u", "--nonblock": "n", "--nb": "n",
                     "--close": "o", "--no-fork": "F", "--timeout": "w", "--wait": "w", "--conflict-exit-code": "E",
                     "--fcntl": "f", "--verbose": "v", "--help": "h", "--version": "V"}, "e")
# GNU time's letters and macOS time's (-l, -h): a word of only these leading a segment is the rest of a `time`.
_TIME_LETTERS = "afhlopqvV"
_WATCH = ("nqs", "d", {"--beep": "b", "--color": "c", "--no-color": "C", "--differences": "d", "--errexit": "e",
                       "--chgexit": "g", "--interval": "n", "--precise": "p", "--equexit": "q", "--no-rerun": "r",
                       "--shotsdir": "s", "--no-title": "t", "--no-wrap": "w", "--exec": "x", "--help": "h",
                       "--version": "v"})
_IONICE = ("cnpPu", "", {"--class": "c", "--classdata": "n", "--pid": "p", "--pgid": "P", "--uid": "u",
                         "--ignore": "t", "--help": "h", "--version": "V"})
_TASKSET = ("", "", {"--all-tasks": "a", "--pid": "p", "--cpu-list": "c", "--help": "h", "--version": "V"})


def _arch(words):
    """macOS arch: its flags (-arm64, -x86_64, -32, -c, ...: an architecture name is any word, so every other `-`
    word is one) and the values of -arch, -d and -e skipped."""
    i = 0
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in ("-arch", "-d", "-e") else 1
    return runner_command(words[i:], {})


def _watch(words):
    """watch hands its words, joined by spaces, to `sh -c`; with -x/--exec it runs them as they are."""
    i, opts = wrapper_options(words, 0, *_WATCH)
    return runner_command(words[i:], opts, shlex.join if "x" in opts else " ".join)


def _ionice(words):
    """ionice [-c class] [-n level] [-t] COMMAND; with -p, -P or -u the words after are ids and it runs none."""
    i, opts = wrapper_options(words, 0, *_IONICE)
    return "" if None not in opts and opts.keys() & {"p", "P", "u"} else runner_command(words[i:], opts)


def _taskset(words):
    """taskset [options] MASK COMMAND (the mask a -c list with -c); with -p it runs none."""
    i, opts = wrapper_options(words, 0, *_TASKSET)
    return "" if None not in opts and "p" in opts else runner_command(words[i + 1:], opts)


def _time_rest(words):
    """The line a `time` runs when strip_keywords dropped the reserved word and left its options leading the segment
    (`time -o FILE git ...`): bash and zsh run `-o` as the command then, but `command time` and /usr/bin/time read
    them, so they are read as time's options (WRAPPER_TABLES), an over-refusal at worst. None when words[0] is not
    one of time's options: a word of _TIME_LETTERS up to its first valued letter, or one of time's long options."""
    valued, _, longs, _ = WRAPPER_TABLES["time"]
    word = words[0]
    if word.startswith("--"):
        known = long_option(word.partition("=")[0], longs) is not None
    else:
        letters = next((word[1:k + 2] for k, c in enumerate(word[1:]) if c in valued), word[1:])
        known = bool(letters) and all(c in _TIME_LETTERS for c in letters)
    return shlex.join(words[wrapper_options(words, 0, *WRAPPER_TABLES["time"])[0]:]) if known else None


_LINES = {"arch": _arch, "flock": lambda words: file_runner(words, *_FLOCK), "watch": _watch, "ionice": _ionice,
          "taskset": _taskset, **SHELL_LINES, **PROCESS_LINES}


def runner_line(words, envs):
    """The shell line the runner in words[0] runs, for strip_prefix's " split": xargs (xargs_command), find's -exec,
    -execdir, -ok and -okdir commands joined with ` ; ` (find_commands, which sets " cwd" in `envs` for the -dir
    ones), arch, flock (file_runner), watch, ionice and taskset, the shells and su (SHELL_LINES) and the process
    runners (PROCESS_LINES: setsid, script, chrt, numactl, strace, ltrace, xcrun, sandbox-exec); "" when the runner
    runs no command, the unknown line (runner_command) when its options or command word cannot be read. A words[0]
    starting with `-` is the rest of a find that tokens() split at its `\\;` (no command is named `-exec`), read the
    same way, or else the options of a `time` (_time_rest). None when words[0] is no
    runner, or a find (or its rest) runs no command.
    Limits: python -c, perl -e and node -e code is not read as shell. On a lane, check_interpreter_writes
    judges quoted path literals as writes when the program shows a write. It does not judge paths built from
    pieces, here-doc programs, osascript, vi -c, gdb -ex or the contents of script files (sh do.sh, source x, . x, make -f,
    awk -f, --file, -E, --exec, -W file=, -W exec=); awk's words are read by awk_program,
    which refuses its code loads (-i, -l, @load). What such a call writes in the lane's Wuji request folder is checked
    after it runs (zone_guard.shell_writes_check, run by zone-guard.py context for a walled lane and its subagents): a
    changed path outside the walls is undone, its copy kept first in the lane's ledger quarantine (a new file itself,
    then removed; a tracked file's patch, then restored to the request's base); a folder, a special file, a path
    changed before the call or one git cannot restore is left and named. A call that changed the request base or
    moved HEAD to a commit not holding the recorded HEAD is skipped: logged, nothing undone, not blocked."""
    base = os.path.basename(words[0])
    if words[0].startswith("-") or base == "find":
        commands = find_commands(words[1:] if base == "find" else words, envs)
        if commands:
            return " ; ".join(map(shlex.join, commands))
        return None if base == "find" else _time_rest(words)
    if base == "xargs":
        return xargs_command(words[1:])
    line = _LINES.get(base)
    return line(words[1:]) if line else None
