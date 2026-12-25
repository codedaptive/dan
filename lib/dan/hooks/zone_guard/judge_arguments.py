import os
import re

from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.substitutions import substitutions
from dan.hooks.zone_guard.argument_commands import ESCAPE, argument_commands
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.filled import FILLED
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.outside_substitutions import outside_substitutions
from dan.hooks.zone_guard.reparsed_config import reparsed_config
from dan.hooks.zone_guard.rewritten_program import rewritten_program
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.unknown_config import unknown_config
from dan.model.errors import Denied

_GROUP = re.compile(r"\{\s|\{[^{}]*(?:[;&|<>]|\$\(|`)")


def _judge_patch(ctx, args, cwd, envs):
    """Judges the patch files the git command `args` names (inner_git judges a patch on stdin), sending a refusal
    that names no route to GIT_ROUTE."""
    from dan.hooks.zone_guard.inner_git import ROUTES

    previous, ctx.state.TILDE_QUOTES = ctx.state.TILDE_QUOTES, {}
    try:
        check_git_apply(ctx, args, cwd, envs=envs, files_only=True)
    except Denied as error:
        if str(error).startswith(ROUTES):
            raise
        raise Denied(f"{GIT_ROUTE}{error}", error.ask) from None
    finally:
        ctx.state.TILDE_QUOTES = previous


def _judge(ctx, program, rest, cwd, envs):
    if not rest:
        return
    if shell_rewrites(program):
        runs_git = rewritten_program(program, rest) or any(w.startswith(("-c", "--config-env")) for w in rest)
    else:
        runs_git = os.path.basename(program) == "git"
    if runs_git:
        check_git(ctx, [*(FILLED.sub(INPUT, w) for w in rest), INPUT], cwd, envs)
        _judge_patch(ctx, rest, cwd, envs)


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


def _refeed_line(ctx, raw, cwd):
    line = judged_part(f"{FILLED.sub(INPUT, raw)} {INPUT}", INPUT)
    if line is not None:
        _refeed(ctx, line, raw, cwd)


def judge_arguments(ctx, arguments: list[tuple[str, list[str]]], cwd: str | None, envs: dict) -> None:
    """Judges what each of `arguments` (a runner's word and the words after it) may run. A word that is a line of its
    own is re-fed as one, then its part outside substitutions again under reparsed_config's mark: the shell that runs
    the runner runs a substitution, with the real config."""
    for word, after in arguments:
        commands, inside = argument_commands(word)
        if len(commands) == 1 and len(" ".join(commands[0][0]).split()) == 1:
            _judge(ctx, commands[0][2][0] if commands[0][2] else "", after, cwd, envs)
            if _line_runs(ctx, inside, cwd, envs):
                for inner in substitutions(word):
                    _refeed(ctx, FILLED.sub(INPUT, inner), inner, cwd)
        elif _line_runs(ctx, commands + inside, cwd, envs):
            raw = ESCAPE.sub("", word)
            _refeed_line(ctx, raw, cwd)
            mark = unknown_config(raw)
            if mark and not mark.keys() <= ctx.state.EXPORTED.keys():
                with reparsed_config(ctx, raw):
                    _refeed_line(ctx, outside_substitutions(raw), cwd)
