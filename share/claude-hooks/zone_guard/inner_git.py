import os
import re

from git_globals import git_globals
from zone_guard.argument_commands import _ESCAPE, argument_commands
from zone_guard.check_git import check_git
from zone_guard.check_jj import check_jj
from zone_guard.lane_session import lane_session
from zone_guard.shell_rewrites import shell_rewrites
from zone_guard.zone_ref_subcommand import _BUILTINS

# The words a runner the guard does not know may fill in or append at run time (parallel's `{}` and `:::` words, a
# loop's item): one word holding `$`, which zone_ref and the subcommand checks take as unknown.
INPUT = "$RUNNER_INPUT"
# A `{...}` placeholder (`{}`, `{1}`, `{.}`): the runner puts its input there.
_FILLED = re.compile(r"\{[^{}]*\}")
# Commands that print, search or compare their arguments and never run them: lanes search and print prose about git
# all the time (`echo git branch -D x`), so their arguments are not judged. sed, awk, perl and find are left out:
# they can run a command; so are less (its `+` and `!` commands), man (its -P pager) and rg (its --pre filter).
_NOT_RUNNERS = frozenset("""
echo printf grep egrep fgrep ggrep cat more head tail wc which type whatis apropos ls jq diff cmp column
cut tr sort uniq nl fold test [
""".split())
# The jj subcommands that can move a bookmark, or set an alias that does, as check_jj's zone-bookmark check reads them.
_JJ_MOVES = {"bookmark", "b", "config"}


def _program(program, rest, envs):
    """What the program word `program` runs with the words `rest` after it: "git" or "jj" by its basename; for a word
    the shell rewrites (`$G`, `/usr/bin/gi[t]`), which may be either, "git" when a git builtin follows it past git's
    global options (git_globals, with `envs`: `$G -C . branch`) and "jj" when a jj subcommand that can move a bookmark
    follows it; else ""."""
    if not shell_rewrites(program):
        return os.path.basename(program)
    words = [program, *rest]
    sub = git_globals(words, envs)[2]
    if sub < len(words) and words[sub] in _BUILTINS:
        return "git"
    return "jj" if rest[0] in _JJ_MOVES else ""


def _judge(program, rest, cwd, envs):
    """Judges the program word `program` of a command an unlisted runner may run with the words `rest` after it, as
    _program reads it: git's or jj's words, each `{...}` in them made INPUT and INPUT appended, go to check_git (with
    `envs`) or check_jj's zone-bookmark check. With no words after it, it runs no subcommand (`which git`) and
    passes; so does any other program (`cp *.py dest/`, `stat $A $B`)."""
    if not rest:
        return
    name = _program(program, rest, envs)
    filled = [*(_FILLED.sub(INPUT, w) for w in rest), INPUT]
    if name == "git":
        check_git(filled, cwd, envs)
    elif name == "jj":
        check_jj(filled, cwd, False)


def inner_git(cmd, words, cwd, envs):
    """In a lane session, judges the git and jj commands that the command `words` (its basename `cmd`, neither git
    nor jj, nor one of _NOT_RUNNERS) may run with its arguments, for a runner nobody listed (`parallel git branch -D
    ::: zone/x`). Each argument is split the way the shell splits it, its quotes removed for that reading
    (argument_commands: quotes and backslashes removed, split at separators, VAR= and wrappers dropped). A one-word argument is a program the argv words after
    it may be handed to (_judge). In a longer argument, a line, a command whose program word the shell rewrites
    (`'$G branch -D zone/x'`) is judged by _judge with its segment's words. When a command of the line runs git or
    jj, or a runner strip_prefix reads (`'true; git branch -D {}'`, `'env git ...'`, `'sh -c "git ..."'`), the
    quote-stripped reading only decides that: check_command judges the argument as written, its leading `+` or `!`
    dropped (argument_commands' _ESCAPE), after the same replacement, so the guard's own tokenizer reads its quotes.
    Over-refuses an argument of another command that only names such a command.
    Limits (Orc ruling #16236, fact 2035241d): code in another language is not judged (python -c, perl -e,
    node -e, awk system(), osascript, vi -c, gdb -ex), nor are the contents of script files (sh do.sh, source x, . x,
    make -f)."""
    if cmd in ("git", "jj") or cmd in _NOT_RUNNERS or not lane_session():
        return
    for k, word in enumerate(words[1:], 2):
        commands = argument_commands(word)
        if len(commands) == 1 and len(commands[0][0].split()) == 1:
            _judge(commands[0][2][0] if commands[0][2] else "", words[k:], cwd, envs)
            continue
        runs = False
        for _, own, rest in commands:
            if rest and shell_rewrites(rest[0]):
                _judge(rest[0], rest[1:], cwd, envs)
            elif own.get(" split") or (rest and os.path.basename(rest[0]) in ("git", "jj")):
                runs = True
        if runs:
            from zone_guard.check_command import check_command   # here: check_command reaches check_tool, which calls this
            check_command(f"{_FILLED.sub(INPUT, _ESCAPE.sub('', word))} {INPUT}", cwd)
