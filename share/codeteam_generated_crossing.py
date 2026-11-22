"""generated_crossing: which of a request's paths outside its lane's walls are generated files it may carry (§18).

A generated file is rebuilt from inputs that may lie in another lane, so a request that changes the inputs carries the
regenerated file with it even past its walls. A path outside the walls is allowed when it matches a generated glob of
generated_key's mapping and one of that glob's inputs matches another changed path, inside or outside the walls.
For land's G1 (bin/land_v55) and the hooks' zone guard to call, so both give one answer; each already builds the
lane's Walls with lane_walls.load_walls.

Globs match as the walls do (lane_path_matches.path_matches), so one rule decides both: the exact path, a folder name
covering everything under it (an input such as `distribution/hooks` is a folder), else fnmatchcase, case-sensitive,
with `*` crossing "/" so `*/Name.swift` reaches any depth. Each glob is matched against the full repo-relative path,
not a bare file name matching in any folder: §18's "wherever they lie" means past any lane's walls.
Needs share on sys.path. Stdlib only.
"""
from collections.abc import Iterable, Mapping

from lane_path_matches import path_matches
from lane_walls import Walls, refused_by


def generated_crossing(changed: Iterable[str], walls: Walls,
                       generated: Mapping[str, tuple[str, ...]]) -> tuple[list[str], list[str]]:
    """(allowed, not_allowed): the changed paths outside walls, in the order given; inside paths are in neither."""
    paths = list(changed)
    allowed, not_allowed = [], []
    for path in paths:
        if refused_by(path, walls) is None:
            continue
        crosses = any(path_matches(path, gen)
                      and any(path_matches(o, inp) for inp in inputs for o in paths if o != path)
                      for gen, inputs in generated.items())
        (allowed if crosses else not_allowed).append(path)
    return allowed, not_allowed
