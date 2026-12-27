from dan.hooks.zone_guard.sed_script_targets import sed_script_targets
from dan.hooks.zone_guard.sed_scripts import sed_scripts
from dan.hooks.zone_guard.writer_options import writer_options


def sed_runner_words(cmd: str, words: list[str]) -> list[str]:
    positions = []
    options = list(writer_options(cmd, words[1:], positions=positions))
    scripts, _ = sed_scripts(options)
    result = words[:]
    for index in reversed(scripts):
        kind, value = options[index]
        if kind != "f" and (parsed := sed_script_targets(value)) is not None:
            start = positions[index] + 1
            result[start:start + 1] = parsed[2]
    return result
