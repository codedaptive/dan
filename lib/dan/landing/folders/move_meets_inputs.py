from collections.abc import Iterable


def move_meets_inputs(
    inputs: Iterable[str], inputs_tests: Iterable[str], moved: Iterable[str], moved_tests: Iterable[str]
) -> bool:
    """Whether the inputs and the tests they reach share a path with the moved files and the tests those reach."""
    return not {*inputs, *inputs_tests}.isdisjoint({*moved, *moved_tests})
