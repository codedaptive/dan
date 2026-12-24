import os
import re

from dan.hooks.words.substitutions import substitutions
from dan.hooks.zone_guard.argument_commands import ESCAPE, argument_commands
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.filled_template import FILLED
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.rewritten_program import rewritten_program
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_GROUP = re.compile(r"\{\s|\{[^{}]*(?:[;&|<>]|\$\(|`)")


def _judge(ctx, program, rest, cwd, envs):
    """Judges the program word `program` of a command an unlisted runner may run with the words `rest` after it, each
    `{...}` in them made INPUT and INPUT appended: a word the shell rewrites (shell_rewrites: `$G`, a glob, `=git`, a
    substitution), which may be git (check_git, with `envs`); else git's words by check_git, by its basename;
    any other program's words are not judged here. With no words after it, it runs no subcommand (`which git`) and
    passes; so does a rewritten word followed by options only, which name
    no subcommand (`pytest $(git ls-files tests) -q`), and any other program (`stat $A $B`)."""
    if not rest:
        return
    filled = [*(FILLED.sub(INPUT, w) for w in rest), INPUT]
    name = os.path.basename(program)
    if shell_rewrites(program):
        if rewritten_program(program, rest):
            check_git(ctx, filled, cwd, envs)
    elif name == "git":
        check_git(ctx, filled, cwd, envs)


def _line_runs(ctx, commands, cwd, envs):
    """Judges each command of `commands` (argument_commands' tuples) whose program word the shell rewrites by _judge
    with its own words; True when one runs a program outside NOT_RUNNERS (git and another unlisted runner among
    them), or a runner strip_prefix reads (env -S, sudo -s)."""
    runs = False
    for _, own, rest in commands:
        if rest and shell_rewrites(rest[0]):
            _judge(ctx, rest[0], rest[1:], cwd, envs)
        elif own.get(" split") or (rest and os.path.basename(rest[0]) not in NOT_RUNNERS):
            runs = True
    return runs


def _refeed(ctx, line, raw, cwd):
    """Judges the re-fed `line` by check_command, with ctx.state.REFEED raised for the call so check_command_word does
    not refuse INPUT as a command word there, but inner_git refuses a segment INPUT leads with any other word after
    it (placeholder_program). Not raised when the argument `raw` it came from (before FILLED) holds a `{...}` the
    shell runs commands in (_GROUP): FILLED makes all of it INPUT, so a refused INPUT is the only judgment of the
    commands inside it (`parallel '{ git branch -D zone/x; }' ::: a`, `'{a;git branch -D zone/x}'`)."""
    check_command = ctx.check_command
    if _GROUP.search(raw):
        check_command(ctx, line, cwd)
        return
    ctx.state.REFEED += 1
    try:
        check_command(ctx, line, cwd)
    finally:
        ctx.state.REFEED -= 1


def judge_arguments(ctx, arguments: list[tuple[str, list[str]]], cwd: str | None, envs: dict) -> None:
    for word, after in arguments:
        commands, inside = argument_commands(word)
        if len(commands) == 1 and len(commands[0][0].split()) == 1:
            _judge(ctx, commands[0][2][0] if commands[0][2] else "", after, cwd, envs)
            if _line_runs(ctx, inside, cwd, envs):
                for inner in substitutions(word):
                    _refeed(ctx, FILLED.sub(INPUT, inner), inner, cwd)
        elif _line_runs(ctx, commands + inside, cwd, envs):
            raw = ESCAPE.sub("", word)
            line = judged_part(f"{FILLED.sub(INPUT, raw)} {INPUT}", INPUT)
            if line is not None:
                _refeed(ctx, line, raw, cwd)
