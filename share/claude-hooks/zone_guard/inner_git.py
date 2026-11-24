import os
import re

from zone_guard.check_git import check_git
from zone_guard.check_jj import check_jj
from zone_guard.lane_session import lane_session

# The words a runner the guard does not know may fill in or append at run time (parallel's `{}` and `:::` words, a
# loop's item): one word holding `$`, which zone_ref and the subcommand checks take as unknown.
INPUT = "$RUNNER_INPUT"
# A `{...}` placeholder (`{}`, `{1}`, `{.}`): the runner puts its input there.
_FILLED = re.compile(r"\{[^{}]*\}")
# Commands that print, search or compare their arguments and never run them: lanes search and print prose about git
# all the time (`rg 'git push' docs/`, `echo git branch -D x`), so their arguments are not judged. sed, awk, perl
# and find are left out: they can run a command.
_NOT_RUNNERS = frozenset("""
echo printf rg grep egrep fgrep ggrep cat less more head tail wc man which type whatis apropos ls jq diff cmp column
cut tr sort uniq nl fold test [
""".split())


def inner_git(cmd, words, cwd, envs):
    """In a lane session, judges the git and jj commands that the command `words` (its basename `cmd`, neither git
    nor jj, nor one of _NOT_RUNNERS) may run with its arguments, for a runner nobody listed (`parallel git branch -D ::: zone/x`). An argument
    whose basename is git or jj starts such a command: the words after it, each `{...}` in them made INPUT and INPUT
    appended, go to check_git (with `envs`) or check_jj's zone-bookmark check; one with no words after it (`which
    git`) runs no subcommand and passes. An argument holding a line whose first word is git or jj (`'git branch -D
    {}'`) is judged as that line by check_command, after the same replacement. Over-refuses an argument of another
    command that only names such a command."""
    if cmd in ("git", "jj") or cmd in _NOT_RUNNERS or not lane_session():
        return
    for k, word in enumerate(words[1:], 2):
        first = word.split(maxsplit=1)
        program = os.path.basename(first[0]) if first else ""
        if program not in ("git", "jj"):
            continue
        if len(first) > 1:
            from zone_guard.check_command import check_command   # here: check_command reaches check_tool, which calls this
            check_command(f"{_FILLED.sub(INPUT, word)} {INPUT}", cwd)
        elif words[k:]:
            rest = [*(_FILLED.sub(INPUT, w) for w in words[k:]), INPUT]
            if program == "git":
                check_git(rest, cwd, envs)
            else:
                check_jj(rest, cwd, False)
