_KEYS = ("unplaced", "reach_answer", "g7_second", "g7_second_passed")


def copy_unplaced(source: dict, target: dict) -> None:
    for key in _KEYS:
        target.pop(key, None)
    target.update((key, source[key]) for key in _KEYS if key in source)
