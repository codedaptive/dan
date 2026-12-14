import string

from dan.hooks.words.runner_command import RUNNER_COMMAND
from dan.hooks.words.tokens import tokens
from dan.hooks.words.wrapper_options import wrapper_options

# The line of a shell that reads its commands from stdin, which the guard cannot see: one word holding `$`, which
# check_command_word refuses as a command word in a lane session.
SHELL_STDIN = "$SHELL_STDIN"
# The script operands that name stdin.
_STDIN = ("-", "/dev/stdin", "/dev/fd/0")
# bash, sh, zsh, dash, ash, ksh, mksh, csh and tcsh: every letter may be one of their flags (zsh names almost all of
# them); -o and -O (bash, ksh, zsh), ksh's -R and mksh's -T take a value, and so do bash's --rcfile and --init-file
# and zsh's --emulate ("#"). The other long options are bash's (bash(1)), --help and --version ("!": they print
# and run nothing); one not listed makes the line unknown. `+` options (`+O extglob`) are read as their `-` form.
_SHELL = ("oORT#", "", {"--rcfile": "#", "--init-file": "#", "--emulate": "#", "--login": "l", "--restricted": "r",
                        "--verbose": "v", "--debugger": "+", "--dump-po-strings": "+", "--dump-strings": "+",
                        "--noediting": "+", "--noprofile": "+", "--norc": "+", "--posix": "+", "--pretty-print": "+",
                        "--help": "!", "--version": "!"}, string.ascii_letters + string.digits)
# fish's getopt string `+hPilNnvc:C:p:d:f:D:o:` (fish.cpp): -c/--command and -C/--init-command both run a line.
_FISH = ("cCpdfDo", "", {"--command": "c", "--init-command": "C", "--profile": "p", "--debug": "d", "--features": "f",
                         "--debug-stack-frames": "D", "--debug-output": "o", "--private": "P", "--interactive": "i",
                         "--login": "l", "--no-execute": "n", "--no-config": "N", "--version": "v", "--help": "h"})
# util-linux su's options that take a value (-c, -g, -G, -s, -w), its long ones and -p (-m's other name); macOS su
# takes flags only (-f, -l, -m) and hands the words after the user to the shell, so a -c there is the shell's.
_SU = ("cgGsw", "", {"--command": "c", "--session-command": "c", "--group": "g", "--supp-group": "G", "--shell": "s",
                 "--whitelist-environment": "w", "--login": "l", "--preserve-environment": "m", "--pty": "P",
                 "--fast": "f", "--help": "h", "--version": "V"}, "p")


def _shell_options(words):
    """(the index of the shell's first operand, its options) as wrapper_options reads them with _SHELL, a `+` word
    read as its `-` form."""
    i, opts = wrapper_options(words, 0, *_SHELL)
    while i < len(words) and len(words[i]) > 1 and words[i][0] == "+" and words[i - 1:i] != ["--"]:
        j, more = wrapper_options(["-" + words[i][1:], *words[i + 1:]], 0, *_SHELL)
        i, opts = i + j, {**opts, **more}
    return i, opts


def _posix(words):
    """bash, sh, zsh, dash, ash, ksh, mksh, csh and tcsh: with -c among the options (alone or in a cluster), the first
    word after them is the line the shell runs. Without -c, a shell given -s, no operand, or `-` or /dev/stdin as its
    script reads its commands from stdin: SHELL_STDIN. A script operand runs a file the guard cannot see: "" (a
    named limit). An option _SHELL does not name: RUNNER_COMMAND."""
    i, opts = _shell_options(words)
    if None in opts:
        return RUNNER_COMMAND
    if "c" in opts:
        return words[i] if i < len(words) else ""
    if "!" in opts:
        return ""
    return SHELL_STDIN if "s" in opts or i >= len(words) or words[i] in _STDIN else ""


def _reads_apart(lines):
    """Whether `lines` joined with " ; " give the words of each line read on its own, with ";" between them. fish
    parses each -c/-C line apart, and reads stdin after them (SHELL_STDIN), so a comment or an open quote in one must
    not swallow the next."""
    try:
        return tokens(" ; ".join(lines)) == [word for n, line in enumerate(lines)
                                             for word in ([";"] if n else []) + tokens(line)]
    except ValueError:
        return False


def _fish(words):
    """fish runs every one of its -C/--init-command lines, then every one of its -c/--command lines, each kind in
    the order given, in one process (a `cd` in one moves the next), joined with " ; "; lines the join would read
    otherwise than one by one (_reads_apart) are RUNNER_COMMAND. Without -c, with no script operand or with `-` or
    /dev/stdin as its script, it reads stdin after them (SHELL_STDIN, the last line of the join and judged with the
    others); -v and -h print and run nothing."""
    every = []
    i, opts = wrapper_options(words, 0, *_FISH, every=every)
    if None in opts:
        return RUNNER_COMMAND
    lines = [val for k in "Cc" for key, val in every if key == k]
    if not opts.keys() & {"c", "v", "h"} and (i >= len(words) or words[i] in _STDIN):
        lines.append(SHELL_STDIN)
    if len(lines) > 1 and not _reads_apart(lines):
        return RUNNER_COMMAND
    return " ; ".join(lines)


def _su(words):
    """su's -c/--command line, read wherever it stands: util-linux's getopt permutes its options among the user and
    the shell's arguments, and macOS su hands `bob -c LINE` to the shell, which runs LINE. Without one, su with a
    script after the user runs it ("", a named limit), and with no more than the user (and `-`) starts a shell that
    reads stdin (SHELL_STDIN). An option _SU does not name: RUNNER_COMMAND."""
    i, operands = 0, 0
    while i < len(words):
        i, opts = wrapper_options(words, i, *_SU)
        if None in opts:
            return RUNNER_COMMAND
        if "c" in opts:
            return opts["c"]
        operands += i < len(words) and words[i] != "-"
        i += 1
    return SHELL_STDIN if operands < 2 else ""


SHELL_LINES = {**dict.fromkeys(("bash", "sh", "zsh", "dash", "ash", "ksh", "mksh", "csh", "tcsh"), _posix),
               "fish": _fish, "su": _su}
