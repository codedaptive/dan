from dan.hooks.words.file_runner import file_runner
from dan.hooks.words.runner_command import RUNNER_COMMAND, runner_command
from dan.hooks.words.wrapper_options import wrapper_options

# Each runner's options as wrapper_options reads them: (the letters taking a value, the long options with the letter
# each reads as, the flag letters no long option names), from util-linux's setsid, chrt and script, numactl's,
# strace's and ltrace's man pages, and macOS's script and sandbox-exec. An option a table does not name makes the
# runner's line unknown (runner_command): its value may be the word read as the command.
_SETSID = ("", {"--ctty": "c", "--fork": "f", "--wait": "w", "--help": "h", "--version": "V"})
_CHRT = ("TPD", {"--sched-runtime": "T", "--sched-period": "P", "--sched-deadline": "D", "--max": "m", "--pid": "p",
                 "--all-tasks": "a", "--batch": "b", "--deadline": "d", "--fifo": "f", "--idle": "i", "--other": "o",
                 "--rr": "r", "--reset-on-fork": "R", "--verbose": "v", "--help": "h", "--version": "V"})
_NUMACTL = ("imNCpPwSfILMo", {"--interleave": "i", "--membind": "m", "--cpunodebind": "N", "--physcpubind": "C",
                              "--preferred": "p", "--preferred-many": "P", "--weighted-interleave": "w", "--shm": "S",
                              "--file": "f", "--shmid": "I", "--length": "L", "--mode": "M", "--offset": "o",
                              "--all": "a", "--balancing": "b", "--localalloc": "l", "--show": "s", "--hardware": "H",
                              "--huge": "u", "--strict": "t", "--touch": "T", "--dump": "d", "--dump-nodes": "D",
                              "--help": "h", "--version": "V"})
_STRACE = ("abeEIoOpPsSuUX", {"--output": "o", "--attach": "p", "--trace-path": "P", "--string-limit": "s",
                              "--user": "u", "--env": "E", "--summary-sort-by": "S", "--columns": "a"},
           "AcCdDfFhiknqrtTvVwxyYzZ")
_LTRACE = ("aADeFlnopsuwx", {"--output": "o", "--align": "a", "--indent": "n", "--library": "l"}, "bcCdfhiLrStTV")
# util-linux script's valued letters (-t's value is optional there, macOS's -t takes one) and long options.
_SCRIPT = ("BEImOoTt", {"--command": "c", "--log-io": "B", "--echo": "E", "--log-in": "I", "--logging-format": "m",
                        "--log-out": "O", "--output-limit": "o", "--log-timing": "T", "--timing": "t", "--append": "a",
                        "--return": "e", "--flush": "f", "--force": "F", "--quiet": "q", "--help": "h",
                        "--version": "V"}, "dkpr")
# xcrun's options (xcrun(1)): those that take a value, and its flags. -f/--find and the --show-* ones print a path
# and run nothing.
_XCRUN_VALUED = {"-sdk", "--sdk", "-toolchain", "--toolchain"}
_XCRUN_FLAGS = {"-h", "--help", "--version", "-v", "--verbose", "-l", "--log", "-n", "--no-cache", "-k",
                "--kill-cache", "-r", "--run"}


def _words_after(table, words):
    """The command a runner runs after its options (runner_command; "" when none is named)."""
    i, opts = wrapper_options(words, 0, table[0], "", *table[1:])
    return runner_command(words[i:], opts)


def _chrt(words):
    """chrt [options] PRIORITY COMMAND...; with -p (a running pid) or -m (print the limits) it runs none."""
    i, opts = wrapper_options(words, 0, _CHRT[0], "", _CHRT[1])
    return "" if None not in opts and opts.keys() & {"p", "m"} else runner_command(words[i + 1:], opts)


def _xcrun(words):
    """xcrun [options] TOOL ARGS...: the tool with its arguments; "" for -f/--find and --show-* (no tool runs), the
    unknown line for an option xcrun(1) does not list."""
    i = 0
    while i < len(words) and words[i].startswith("-"):
        if words[i] in ("-f", "-find", "--find") or words[i].startswith(("--show", "-show")):
            return ""
        if words[i] not in _XCRUN_VALUED | _XCRUN_FLAGS:
            return RUNNER_COMMAND
        i += 2 if words[i] in _XCRUN_VALUED else 1
    return runner_command(words[i:], {})


PROCESS_LINES = {
    "setsid": lambda words: _words_after(_SETSID, words),
    "chrt": _chrt,
    "numactl": lambda words: _words_after(_NUMACTL, words),
    "strace": lambda words: _words_after(_STRACE, words),
    "ltrace": lambda words: _words_after(_LTRACE, words),
    "script": lambda words: file_runner(words, *_SCRIPT),
    "xcrun": _xcrun,
    "sandbox-exec": lambda words: _words_after(("fnpD", {}), words),
}
