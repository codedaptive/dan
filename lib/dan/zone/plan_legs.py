from pathlib import Path

from dan.zone._kind_runs import _kind_runs
from dan.zone.cargo_leg import cargo_leg
from dan.zone.plan import plan_tests
from dan.zone.real_rel import real_rel


def plan_legs(path: Path, rel: str, owned: bool, group: str, kinds: bool, *, ports) \
        -> tuple[list[tuple], list[tuple[str, str]], list[str]]:
    if owned:
        path, rel = real_rel(path, rel, ports=ports)
    root = Path(*path.parts[:len(path.parts) - len(Path(rel).parts)])
    runs, skipped = plan_tests(path, rel, owned, group, kinds, ports=ports)
    legs, kind_skipped, words = _kind_runs(runs, root, group, skip_files=kinds or owned, ports=ports)
    if nested := cargo_leg(path, rel, group, kinds, ports=ports):
        legs.append(nested)
    return legs, skipped + kind_skipped, words
