from collections.abc import Callable
from itertools import repeat

from dan.hooks.zone_guard.handed_prefix import handed_prefix
from dan.hooks.zone_guard.interpreter_literals import interpreter_literals
from dan.hooks.zone_guard.interpreter_runner import interpreter_runner
from dan.hooks.zone_guard.interpreter_write_targets import interpreter_write_targets
from dan.hooks.zone_guard.judge_substitutions import judge_substitutions
from dan.hooks.zone_guard.program_text import program_text


def _shell_lines(cmd, code):
    if interpreter_runner(cmd, code):
        for literal in interpreter_literals(code):
            if any(char.isspace() for char in literal):
                yield literal.strip("|").strip() if cmd == "perl" else literal


def check_interpreter_writes(ctx, cmd: str, words: list[str], cwd: str | None,
                             write: Callable[[object, str, str | None, str], None] | None,
                             packages_only: bool, envs: dict, stdin: object, process: bool) -> None:
    program = program_text(cmd, words)
    if not program:
        return
    _, code = program
    if write is not None:
        for target in interpreter_write_targets(cmd, words):
            write(ctx, target, cwd, f"{cmd} code writing")
    if cmd == "perl" and "`" in code:
        judge_substitutions(ctx, code, repeat([(cwd, stdin)]), packages_only, envs, process)
    for line in _shell_lines(cmd, code):
        ctx.check_command(ctx, line, cwd, packages_only, envs, stdin, process, handed_prefix(envs))
