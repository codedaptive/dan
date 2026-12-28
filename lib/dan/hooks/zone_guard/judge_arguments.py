import os
import re

from dan.hooks.words.brace_words import brace_words
from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.substitutions import substitutions
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.argument_commands import ESCAPE, argument_commands
from dan.hooks.zone_guard.check_command_word import INPUT
from dan.hooks.zone_guard.check_git import check_git
from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.current_shell_runners import CURRENT_SHELL_RUNNERS
from dan.hooks.zone_guard.filled import FILLED
from dan.hooks.zone_guard.git_routed import git_routed
from dan.hooks.zone_guard.has_config_option import has_config_option
from dan.hooks.zone_guard.judged_part import judged_part
from dan.hooks.zone_guard.kept_spans import kept_spans
from dan.hooks.zone_guard.lone_word import lone_word
from dan.hooks.zone_guard.not_runners import NOT_RUNNERS
from dan.hooks.zone_guard.reparsed_config import reparsed_config
from dan.hooks.zone_guard.rewritten_program import rewritten_program
from dan.hooks.zone_guard.runner_text import runner_text
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.unknown_config import unknown_config
from dan.model.errors import Denied

_PLACEHOLDER = re.compile(r"(?<!\$)" + FILLED.pattern)
_SPLIT_GROUP = re.compile(r"\{(?:\\.|[^\\\s(`])*\s[^(`]*\}", re.S)
_GROUP = re.compile(r"\{\s|\{[^{}]*(?:[;&|<>\n]|\$\(|`)")


def _judge_patch(ctx, args, cwd, envs):
    """Judges the patch files the git command `args` names (inner_git judges a patch on stdin), sending a refusal
    that names no route to GIT_ROUTE."""
    previous, ctx.state.TILDE_QUOTES = ctx.state.TILDE_QUOTES, {}
    try:
        check_git_apply(ctx, args, cwd, envs=envs, files_only=True)
    except Denied as error:
        raise git_routed(error) from None
    finally:
        ctx.state.TILDE_QUOTES = previous


def _judge(ctx, program, rest, cwd, envs):
    if not rest:
        return
    if shell_rewrites(program):
        runs_git = rewritten_program(program, rest) or has_config_option(rest)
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
        elif " split" in own or (rest and os.path.basename(rest[0]) not in NOT_RUNNERS):
            runs = True
    return runs


def _refeed(ctx, line, raw, cwd, *, own_input=False):
    """Judges the re-fed `line` by check_command, with ctx.state.REFEED raised for the call so check_command_word does
    not refuse INPUT as a command word there, but inner_git refuses a segment INPUT leads with any other word after
    it (placeholder_program). Not raised when the argument `raw` it came from (before FILLED) holds a `{...}` the
    shell runs commands in (_GROUP): FILLED makes all of it INPUT, so a refused INPUT is the only judgment of the
    commands inside it (`parallel '{ git branch -D zone/x; }' ::: a`, `'{a;git branch -D zone/x}'`)."""
    check_command = ctx.check_command
    held, ctx.state.OWN_INPUT = ctx.state.OWN_INPUT, ctx.state._depth + 1 if own_input else 0
    try:
        if _GROUP.search(raw):
            check_command(ctx, line, cwd)
            return
        ctx.state.REFEED += 1
        try:
            check_command(ctx, line, cwd)
        finally:
            ctx.state.REFEED -= 1
    finally:
        ctx.state.OWN_INPUT = held


def _kept_group(group):
    return INPUT if _SPLIT_GROUP.fullmatch(group[0]) or brace_words(group[0]) == [group[0]] else group[0]


def _readings(raw):
    return dict.fromkeys((FILLED.sub(INPUT, raw), _PLACEHOLDER.sub(_kept_group, raw)))


def _refeed_inner(ctx, inner, cwd):
    for text in _readings(inner):
        _refeed(ctx, text, inner, cwd)


def _refeed_line(ctx, raw, cwd):
    for text in _readings(raw):
        line = judged_part(f"{text} {INPUT}", INPUT)
        if line is not None:
            _refeed(ctx, line, raw, cwd, own_input=_appended_only(line, text))


def _appended_only(line, filled):
    try:
        own, words = tokens(filled), tokens(line)
    except ValueError:
        return False
    return INPUT not in own and words == [*own, INPUT]


def _own_text(word, spans):
    """`word` with each of its `spans` (kept_spans) that is not kept emptied of its commands."""
    out, start = [], 0
    for begin, end, kept in spans:
        if not kept:
            out += word[start:begin], "``" if word[begin] == "`" else "$()"
            start = end
    return "".join([*out, word[start:]])


def judge_arguments(ctx, cmd: str, arguments: list[tuple[str, list[str]]], cwd: str | None, envs: dict) -> None:
    """Judges what each of `arguments` (a word of the runner `cmd` and the words after it) may run. A word that is a
    line of its own is re-fed as one, then again under reparsed_config's mark without the substitutions the shell that
    runs the runner runs, with the real config (runner_text). In a word that is one command of one word, the
    substitutions are re-fed, then those left to the runner's shell again under that mark. A substitution of a line
    that kept_spans says the outer shell runs is re-fed on its own before that line, which is re-fed with it emptied.
    Once a line held one, the exports `arguments` make end with them, unless `cmd` runs its text in the current shell
    (CURRENT_SHELL_RUNNERS): those stay for the segments after it."""
    exported = dict(ctx.state.EXPORTED)
    outer = False
    for word, after in arguments:
        commands, inside = argument_commands(word, session=ctx.env)
        if lone_word(commands):
            if declared_pairs([cmd]) is None:
                _judge(ctx, commands[0][2][0] if commands[0][2] else "", after, cwd, envs)
            if _line_runs(ctx, inside, cwd, envs):
                for inner in substitutions(word):
                    _refeed_inner(ctx, inner, cwd)
                text = runner_text(ctx.state.TOP_LEVEL_COMMAND, word)
                with reparsed_config(ctx, text):
                    for inner in substitutions(text):
                        _refeed_inner(ctx, inner, cwd)
        elif _line_runs(ctx, commands + inside, cwd, envs):
            spans = kept_spans(ctx.state.TOP_LEVEL_COMMAND, word)
            outer = outer or not all(kept for _, _, kept in spans)
            for inner in (inner for begin, end, kept in spans if not kept for inner in substitutions(word[begin:end])):
                _refeed_inner(ctx, inner, cwd)
            raw = ESCAPE.sub("", _own_text(word, spans))
            _refeed_line(ctx, raw, cwd)
            if unknown_config(raw):
                with reparsed_config(ctx, raw):
                    _refeed_line(ctx, ESCAPE.sub("", runner_text(ctx.state.TOP_LEVEL_COMMAND, word)), cwd)
    if outer and cmd not in CURRENT_SHELL_RUNNERS:
        ctx.state.EXPORTED = exported
