from collections.abc import Iterable


def ccjin_admits(cls: str, running: list[str], waiting: Iterable[str], slots: int, dev_share: int) -> bool:
    free = slots - len(running)
    other_is_dev = cls != "dev"
    if slots < 2 or not any((c == "dev") == other_is_dev for c in waiting):
        return free > 0
    dev_share = max(0, min(dev_share, slots - 1))
    other_share = dev_share if other_is_dev else slots - dev_share
    other_running = sum((c == "dev") == other_is_dev for c in running)
    return free > max(0, other_share - other_running)
