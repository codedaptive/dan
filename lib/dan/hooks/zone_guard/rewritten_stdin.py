from dan.hooks.words.shell_lines import SHELL_LINES, SHELL_STDIN
from dan.hooks.zone_guard.runner_input_markers import RUNNER_INPUT_MARKERS
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites


def rewritten_stdin(command: list[str], *, ssh: bool = False) -> bool:
    if not command or not shell_rewrites(command[0]):
        return False
    if len(command) == 1:
        return ssh
    args = [word for word in command[1:] if word not in RUNNER_INPUT_MARKERS]
    return bool(args) and SHELL_LINES["sh"](args) == SHELL_STDIN
