from collections.abc import Iterator

from dan.hooks.zone_guard.filled_template import FILLED
from dan.hooks.zone_guard.runner_input_markers import RUNNER_INPUT_MARKERS
from dan.hooks.zone_guard.target_first_runners import TARGET_FIRST_RUNNERS


def runner_positions(cmd: str, arguments: list[tuple[str, list[str]]]) -> Iterator[tuple[str, list[str], bool]]:
    all_programs = cmd not in TARGET_FIRST_RUNNERS
    leading = TARGET_FIRST_RUNNERS.get(cmd, 0)
    follows_option = False
    for word, after in arguments:
        if leading >= 0 and FILLED.search(word):
            all_programs = True
        if all_programs:
            yield word, after, True
            continue
        if word in RUNNER_INPUT_MARKERS:
            leading = -1
        yield word, after, leading >= 0
        if word.startswith("-"):
            follows_option = True
            continue
        if not follows_option:
            leading -= 1
        follows_option = False
