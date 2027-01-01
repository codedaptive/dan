import json
from dataclasses import replace
from datetime import datetime
from functools import cache
from os.path import normpath
from pathlib import Path

from dan.model.dirty_folder import DirtyFolder
from dan.model.dirty_scan import DirtyScan
from dan.paths.build_output import BUILD_OUTPUT_DIRS
from dan.paths.is_build_output import is_build_output
from dan.paths.kept_lines import kept_lines

CLEAN_COMMAND = "make zone-clean"


def _records(files, directory: Path):
    readable = {}
    unreadable = set()
    if not files.exists(directory):
        return readable, unreadable
    for name in files.list_folder(directory):
        if not name.endswith(".json"):
            continue
        try:
            record = json.loads(files.read_text(directory / name))
        except (OSError, ValueError):
            record = None
        if isinstance(record, dict) and isinstance(record.get("tree"), str):
            readable[name] = record
        else:
            unreadable.add(name)
    return readable, unreadable


def _stem(name: str) -> str:
    return name.removesuffix(next(s for s in (".retired.json", ".landed.json", ".json") if name.endswith(s)))


def _unreadable_paths(files, wo: Path, names: set[str]):
    stems = {_stem(name) for name in names} - {"", ".", ".."}
    if not stems or not files.is_dir(wo):
        return
    for zone in files.list_folder(wo):
        if not files.is_dir(wo / zone):
            continue
        for stem in stems:
            path = wo / zone / stem
            if files.is_dir(path):
                yield path


def _unreadable_zones(names: set[str], paths: set[Path]):
    for name in sorted(names):
        zones = [path.parent.name for path in paths if path.name == _stem(name)]
        yield name, zones[0] if len(zones) == 1 else None


def _state(name: str, record: dict) -> str | None:
    if name.endswith(".landed.json"):
        return "landed"
    if name.endswith(".retired.json") or "retired" in record:
        return "retired"
    return "joined" if "joined" in record else None


def _build_rows(is_dir, git, row: DirtyFolder, paths) -> set[DirtyFolder]:
    tree = row.folder
    roots = {Path(tree)}
    if isinstance(paths, list):
        roots.update(Path(normpath(Path(tree) / path)) for path in paths if isinstance(path, str))
    return {
        replace(row, why=f"build-output:{name}")
        for root in roots if root.is_relative_to(tree)
        for name in BUILD_OUTPUT_DIRS
        if is_dir(root / name) and is_build_output(git, tree, (root / name).relative_to(tree).as_posix())
    }


def _kept(files, team_root: Path, zones: set[str]) -> set[str]:
    kept = set()
    for zone in zones:
        ledger = team_root / "workcrews" / zone / ".ledger.md"
        if files.exists(ledger):
            kept.update(map(normpath, kept_lines(files.read_text(ledger, errors="replace"))))
    return kept


def _zone(record: dict) -> str | None:
    zone = record.get("zone")
    return zone if isinstance(zone, str) else None


def _named(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _cut(name: str, record: dict) -> tuple | None:
    request = _stem(name)
    zone, workspace, branch = (record.get(key) for key in ("zone", "workspace", "branch"))
    if not (_named(request) and record.get("wo", request) == request and _named(zone)):
        return None
    if not (_named(workspace) or _named(branch)):
        return None
    try:
        instant = datetime.fromisoformat(record["cut"])
    except (KeyError, TypeError, ValueError):
        return None
    return None if instant.utcoffset() is None else (request, zone, workspace, branch, instant)


def _unsettled_trees(readable: dict, unreadable: set[str]) -> set[str]:
    stems = {_stem(name) for name in unreadable}
    cuts, unsettled = {}, set()
    for name, record in readable.items():
        tree, cut = normpath(record["tree"]), _cut(name, record)
        if "held" in record or _stem(name) in stems or tree in cuts and (cut is None or cut != cuts[tree]):
            unsettled.add(tree)
        cuts[tree] = cut
    return unsettled


def _withheld(record: dict, unsettled: set[str]) -> bool:
    return normpath(record["tree"]) in unsettled or (
        "retired_reason" in record and not _named(record.get("removed_by")))


def _record_rows(files, git, readable: dict, unsettled: set[str]) -> tuple[set[DirtyFolder], set[DirtyFolder]]:
    is_dir = cache(files.is_dir)
    residue, active = set(), set()
    for name, record in readable.items():
        state = _state(name, record)
        if not is_dir(record["tree"]) or state == "retired" and _withheld(record, unsettled):
            continue
        row = DirtyFolder(
            record["tree"], f"on-disk-after-{state}" if state else "on-disk-unjoined", CLEAN_COMMAND,
            _zone(record), _stem(name),
            "joined" if state == "landed" or "joined" in record
            else "retired-before-join" if state == "retired" else "unjoined",
        )
        (residue if state else active).update((row, *_build_rows(is_dir, git, row, record.get("paths"))))
    return residue, active


def _observed(observe, row: DirtyFolder) -> DirtyFolder:
    if observe is None or row.state != "joined" or row.zone is None:
        return row
    observation = observe(row.zone, row.request)
    if observation is None:
        return row
    state, step, reason = observation
    return replace(row, state=state, step=step, reason=reason)


def _listed(rows: set[DirtyFolder], kept: set[str], observe) -> tuple[DirtyFolder, ...]:
    return tuple(sorted(
        (_observed(observe, row) for row in rows if normpath(row.folder) not in kept),
        key=lambda row: (row.folder, row.why, row.request, row.state),
    ))


def dirty_folders(files, git, records: str | Path, *, publication=None) -> DirtyScan:
    directory = Path(records)
    team_root = directory.parent.parent
    readable, unreadable = _records(files, directory)
    unreadable_paths = set(_unreadable_paths(files, team_root / "wo", unreadable))
    unsettled = _unsettled_trees(readable, unreadable) | set(map(str, unreadable_paths))
    residue, active = _record_rows(files, git, readable, unsettled)
    zones = {zone for record in readable.values() if (zone := _zone(record)) is not None}
    for path in unreadable_paths - {Path(normpath(record["tree"])) for record in readable.values()}:
        zones.add(path.parent.name)
        residue.add(DirtyFolder(str(path), "unreadable-record", CLEAN_COMMAND, path.parent.name, path.name))
    kept = _kept(files, team_root, zones)
    observe = None if publication is None else cache(publication.observe)
    return DirtyScan(
        _listed(residue, kept, observe),
        tuple(sorted(unreadable)),
        tuple(_unreadable_zones(unreadable, unreadable_paths)),
        _listed(active, kept, observe),
    )
