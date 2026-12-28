from collections.abc import Callable

from dan.hooks.zone_guard.sed_script_targets import sed_script_targets
from dan.hooks.zone_guard.sed_scripts import sed_scripts
from dan.hooks.zone_guard.writer_options import writer_options


def sed_runner_words(cmd: str, words: list[str], read_script: Callable[[str], str | None]) -> list[str]:
    positions = []
    options = list(writer_options(cmd, words[1:], positions=positions))
    scripts, _ = sed_scripts(options)
    result = words[:]
    for index in reversed(scripts):
        kind, value = options[index]
        text = read_script(value) if kind == "f" else value
        if text is not None and (parsed := sed_script_targets(text)) is not None:
            start = positions[index] + 1
            result[start:start + 1] = parsed[2]
    return result
