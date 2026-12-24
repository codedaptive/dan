from dataclasses import replace

from dan.paths.patterns import lane_area, path_matches
from dan.paths.walls import ORCHESTRATOR, Walls, refused_by
from dan.runtime.owns_lines import owns_lines


_ORC = "orchestrator_owns"
_ORDER = "first lane in team order"


def _array(table: dict, key: str) -> list:
    values = table.get(key)
    return values if isinstance(values, list) else []


def _paths(table: dict, key: str) -> tuple[str, ...]:
    return tuple(value for value in _array(table, key) if isinstance(value, str))


def _walls(manifest: dict, lanes: dict) -> dict[str, Walls]:
    return {
        name: Walls(
            lane=name, zone=str(entry.get("path", "")).strip("/") or ".",
            owns=entry["owns"], lanes=lanes, zone_docs={},
            orchestrator_owns=_paths(manifest, _ORC), lane_shared=_paths(manifest, "lane_shared"),
        )
        for name, entry in lanes.items()
    }


def _winner(path: str, inner: Walls, outer: Walls | None) -> tuple[str, str]:
    refusal = refused_by(path, inner)
    if refusal == ORCHESTRATOR and inner.orchestrator_owned(path):
        return ORCHESTRATOR, _ORC
    if outer and (refusal is None) != (refused_by(path, outer) is None):
        rule = "longer entry" if inner.walled() or outer.walled() else _ORDER
        return (inner.lane if refusal is None else outer.lane), rule
    owner = _outsider_owner(path, inner)
    return owner, _ORDER if owner == _first_lane(path, inner) else "reference doc"


def _first_lane(path: str, inner: Walls) -> str:
    return next((name for name, lane in inner.lanes.items()
                 if any(path_matches(path, pattern) for pattern in lane_area(lane))), ORCHESTRATOR)


def _outsider_owner(path: str, inner: Walls) -> str:
    outsider = replace(inner, lane="", zone="\0", owns=())
    owner = refused_by(path, outsider)
    return _first_lane(path, inner) if owner is None else owner


def _lanes(manifest: dict) -> dict:
    return {
        lane["name"]: {**lane, "owns": _paths(lane, "owns")}
        for lane in _array(manifest, "lanes")
        if isinstance(lane, dict) and isinstance(lane.get("name"), str) and lane["name"]
    }


def owns_overlaps(name: str, manifest: dict, text: str) -> list[str]:
    lanes = _lanes(manifest)
    walls = _walls(manifest, lanes)
    lines = {(owner, path if owner == _ORC else path.strip("/")): line
             for (owner, path), line in owns_lines(text).items()}
    entries = [(owner, path) for owner, lane in lanes.items() for path in lane_area(lane) if (owner, path) in lines]
    targets = entries + [(_ORC, path) for path in _paths(manifest, _ORC) if (_ORC, path) in lines]
    rows = []
    for lane, inner in sorted(entries, key=lines.__getitem__):
        for owner, outer in targets:
            if lane == owner or not path_matches(inner, outer):
                continue
            winner, rule = _winner(inner, walls[lane], walls.get(owner))
            label = owner if owner == _ORC else f"lane {owner}"
            rows.append(
                f'OVERLAP {name}: lane {lane} "{inner}" line {lines[lane, inner]} '
                f'is inside {label} "{outer}" line {lines[owner, outer]}; {winner} wins ({rule})'
            )
    return rows
