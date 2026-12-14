import os

from dan.hooks.harness_guard.command_start import command_start

# Programs that read in their normal use: their words are patterns and the files they read, never files they write, and
# none of them runs a command of its own. The guard does not judge the one write among them, `file -C`, which writes a
# compiled magic file. rg is among them only without --pre, which runs its argument as a command for
# each file (_runs_command). find (-delete, -exec), sed, awk, xargs, git, echo, and the pagers and the programs that
# start one (less, more, ag and ack with --pager) are not among them.
_READ_ONLY = {"grep", "egrep", "fgrep", "rg", "cat", "head", "tail", "wc", "ls", "stat", "file", "diff", "cmp"}


def read_only_program(plain: list[str]) -> bool:
    """Whether the program the plain words `plain` run (its command word's basename, after any leading shell
    keywords, command_start) is one that reads in normal use (_READ_ONLY), given its words (_runs_command)."""
    start = command_start(plain)
    program = os.path.basename(plain[start]) if start < len(plain) else ""
    return program in _READ_ONLY and not _runs_command(program, plain[start + 1:])


def _runs_command(program, args):
    """Whether `args` make the read-only `program` run a command: rg's --pre (`--pre cmd` or `--pre=cmd`)."""
    return program == "rg" and any(a == "--pre" or a.startswith("--pre=") for a in args)
