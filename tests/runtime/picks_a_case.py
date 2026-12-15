"""A case whose name cannot be resolved must remain eligible."""
from check_names import check_names
from picks import picks


def picks_a_case(selector: str, runner_text: str) -> bool:
    return any(name is None or picks(selector, name) for name in check_names(runner_text))
