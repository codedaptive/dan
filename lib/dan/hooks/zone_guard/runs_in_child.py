import os
import re

_PROGRAMS = {"env", "nice", "timeout", "gtimeout", "nohup", "caffeinate", "stdbuf", "chronic", "unbuffer", "sudo",
             "doas", "exec"}
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")


def runs_in_child(prefix):
    """Whether the words `prefix`, the VAR= assignments and wrappers strip_prefix dropped before a command, run that
    command in a child process: whether any word that is not an assignment names one of _PROGRAMS."""
    return any(os.path.basename(w) in _PROGRAMS for w in prefix if not _ASSIGNMENT.match(w))
