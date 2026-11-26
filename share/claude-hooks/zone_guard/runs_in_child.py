import os
import re

# The wrappers strip_prefix drops that are programs: each runs the command after it in a child process, so a cd
# there changes that child's folder and leaves the shell's unchanged. exec is the shell's own, but it replaces the
# shell with the program it runs (`exec cd` runs /usr/bin/cd). The other wrappers (`command`, `builtin`, `time`,
# noglob, nocorrect and `!`) run the command in the shell itself, so a cd behind them moves it.
_PROGRAMS = {"env", "nice", "timeout", "gtimeout", "nohup", "caffeinate", "stdbuf", "chronic", "unbuffer", "sudo",
             "doas", "exec"}
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")


def runs_in_child(prefix):
    """Whether the words `prefix`, the VAR= assignments and wrappers strip_prefix dropped before a command, run that
    command in a child process: whether any word that is not an assignment names one of _PROGRAMS."""
    return any(os.path.basename(w) in _PROGRAMS for w in prefix if not _ASSIGNMENT.match(w))
