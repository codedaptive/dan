from zone_guard.wrapper_options import wrapper_options

# fish's getopt string `+hPilNnvc:C:p:d:f:D:o:` (fish.cpp): -c/--command and -C/--init-command both run a line.
_FISH = ("cCpdfDo", "", {"--command": "c", "--init-command": "C", "--profile": "p", "--debug": "d", "--features": "f",
                         "--debug-stack-frames": "D", "--debug-output": "o", "--private": "P", "--interactive": "i",
                         "--login": "l", "--no-execute": "n", "--no-config": "N", "--version": "v", "--help": "h"})
# util-linux su's options that take a value (-c, -g, -G, -s, -w) and its long ones; macOS su takes flags only and
# hands the words after the user to the shell, so a -c there is the shell's.
_SU = ("cgGsw", {"--command": "c", "--session-command": "c", "--group": "g", "--supp-group": "G", "--shell": "s",
                 "--whitelist-environment": "w", "--login": "l", "--preserve-environment": "m", "--pty": "P",
                 "--fast": "f", "--help": "h", "--version": "V"})


def _posix(words):
    """dash, ash, ksh, mksh, csh and tcsh: with -c among the options (alone or in a cluster), the first word after
    them is the line the shell runs; ksh's -o, -R and mksh's -T take a value. Without -c the shell runs a script or
    reads stdin, which the guard cannot see: ""."""
    i, opts = wrapper_options(words, 0, "oRT")
    return words[i] if "c" in opts and i < len(words) else ""


def _fish(words):
    """fish runs its -C/--init-command line, then its -c/--command line; "" without either."""
    _, opts = wrapper_options(words, 0, *_FISH)
    return " ; ".join(opts[k] for k in "Cc" if k in opts)


def _su(words):
    """su's -c/--command line, read wherever it stands: util-linux's getopt permutes its options among the user and
    the shell's arguments, and macOS su hands `bob -c LINE` to the shell, which runs LINE. "" without one: su then
    starts a login shell or a script the guard cannot see."""
    i = 0
    while i < len(words):
        i, opts = wrapper_options(words, i, _SU[0], "", _SU[1])
        if "c" in opts:
            return opts["c"]
        i += 1
    return ""


SHELL_LINES = {**dict.fromkeys(("dash", "ash", "ksh", "mksh", "csh", "tcsh"), _posix), "fish": _fish, "su": _su}
