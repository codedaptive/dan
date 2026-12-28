import re
from collections.abc import Callable
from itertools import repeat

from dan.hooks.words.deny import deny
from dan.hooks.words.heredoc_texts import heredoc_texts
from dan.hooks.zone_guard.handed_prefix import handed_prefix
from dan.hooks.zone_guard.interpreter_family import interpreter_family
from dan.hooks.zone_guard.interpreter_literals import interpreter_literals
from dan.hooks.zone_guard.interpreter_runner import interpreter_runner
from dan.hooks.zone_guard.interpreter_write_targets import interpreter_write_targets
from dan.hooks.zone_guard.judge_substitutions import judge_substitutions
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.program_source import program_source
from dan.hooks.zone_guard.stdin_file import UNREAD

_RUBY_CLOSE = {"(": ")", "[": "]", "{": "}", "<": ">"}


def _shell_lines(cmd, code):
    if not interpreter_runner(cmd, code):
        return
    for literal in interpreter_literals(code):
        if any(char.isspace() for char in literal):
            if cmd == "perl":
                literal = literal.removeprefix("-|").removeprefix("|-").strip("|").strip()
            yield literal


def _ruby_end(code, start):
    closer = _RUBY_CLOSE.get(start[1], start[1])
    depth, i = 1, start.end()
    while i < len(code):
        if code[i] == closer:
            depth -= 1
            if not depth:
                return i
        elif code[i] == start[1]:
            depth += 1
        i += 2 if code[i] == "\\" else 1
    return None


def _substitutions(family, code):
    if family in ("perl", "ruby") and code.count("`") >= 2:
        yield code
    if family != "ruby":
        return
    for start in re.finditer(r"%x([^\w\s])", code):
        if (end := _ruby_end(code, start)) is not None:
            yield f"`{code[start.end():end]}`"


def _stdin_programs(ctx):
    try:
        bodies = heredoc_texts(ctx.state.TOP_LEVEL_COMMAND, include_quoted=True)
    except ValueError:
        deny("the guard cannot read the here-doc program")
    if not bodies:
        deny("the guard cannot read the program fed on stdin")
    for body in bodies:
        yield body, None


def _programs(ctx, family, words, stdin, write):
    program = program_source(family, words)
    if program == "stdin" and stdin is UNREAD:
        yield from _stdin_programs(ctx)
        return
    while isinstance(program, tuple):
        index, code = program
        yield code, stdin
        if family == "python":
            return
        program = program_source(family, words, index + 1)
    if not isinstance(program, int):
        return
    if write is not None and lane_session(ctx):
        deny(f"the guard cannot read the interpreter switch `{words[program]}`; use a known switch or a script file")
    for word in words[program + 1:]:
        yield word, stdin


def check_interpreter_writes(ctx, cmd: str, words: list[str], cwd: str | None,
                             write: Callable[[object, str, str | None, str], None] | None,
                             packages_only: bool, envs: dict, stdin: object, process: bool) -> None:
    family = interpreter_family(cmd)
    for code, stream in _programs(ctx, family, words, stdin, write):
        for substitution in _substitutions(family, code):
            judge_substitutions(ctx, substitution, repeat([(cwd, stream)]), packages_only, envs, process)
        if write is None:
            continue
        for target in interpreter_write_targets(family, code):
            write(ctx, target, cwd, f"{cmd} code writing")
        for line in _shell_lines(family, code):
            ctx.check_command(ctx, line, cwd, packages_only, envs, stream, process, handed_prefix(envs))
