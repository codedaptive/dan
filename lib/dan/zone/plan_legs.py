from pathlib import Path

from dan.zone._kind_runs import _kind_runs
from dan.zone.plan import plan_tests


def plan_legs(path: Path, rel: str, owned: bool, group: str, kinds: bool, *, ports) \
        -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[str]]:
    root = Path(*path.parts[:len(path.parts) - len(Path(rel).parts)])
    runs, skipped = plan_tests(path, rel, owned, group, kinds, ports=ports)
    legs, kind_skipped, words = _kind_runs(runs, root, group, skip_files=kinds or owned, ports=ports)
    return legs, skipped + kind_skipped, words
