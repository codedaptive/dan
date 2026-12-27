from collections.abc import Callable

from dan.hooks.zone_guard.interpreter_write_targets import interpreter_write_targets


def check_interpreter_writes(ctx, cmd: str, words: list[str], cwd: str | None,
                             write: Callable[[object, str, str | None, str], None]) -> None:
    for target in interpreter_write_targets(cmd, words):
        write(ctx, target, cwd, f"{cmd} code writing")
