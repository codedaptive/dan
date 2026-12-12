from pathlib import Path

from zone_tool.is_assignment import is_assignment


def is_ccjin_run(cmd: list[str]) -> bool:
    words = iter(cmd)
    for word in words:
        name = Path(word).name
        if name == "env" or is_assignment(word):
            continue
        return name == "ccjin" and next(words, None) == "run"
    return False
