"""A case whose name cannot be resolved must remain eligible."""
from check_names import check_names
from dan.testsel.selector_at_word_start import selector_at_word_start


def picks_a_case(selector: str, runner_text: str) -> bool:
    return any(name is None or selector_at_word_start(name, selector) for name in check_names(runner_text))
