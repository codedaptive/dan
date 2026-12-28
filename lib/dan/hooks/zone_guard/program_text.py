from dan.hooks.zone_guard.interpreter_family import interpreter_family
from dan.hooks.zone_guard.program_source import program_source


def program_text(cmd: str, words: list[str]) -> tuple[int, str] | None:
    source = program_source(interpreter_family(cmd), words)
    return source if isinstance(source, tuple) else None
