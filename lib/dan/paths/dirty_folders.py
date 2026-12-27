import json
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


def _build_rows(is_dir, git, tree: str, paths) -> set[DirtyFolder]:
    roots = {Path(tree)}
    if isinstance(paths, list):
        roots.update(Path(normpath(Path(tree) / path)) for path in paths if isinstance(path, str))
    return {
        DirtyFolder(tree, f"build-output:{name}", CLEAN_COMMAND)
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


def dirty_folders(files, git, records: str | Path) -> DirtyScan:
    directory = Path(records)
    team_root = directory.parent.parent
    is_dir = cache(files.is_dir)
    rows = set()
    zones = set()
    readable, unreadable = _records(files, directory)
    unreadable_paths = set(_unreadable_paths(files, team_root / "wo", unreadable))
    for path in unreadable_paths - {Path(record["tree"]) for record in readable.values()}:
        zones.add(path.parent.name)
        rows.add(DirtyFolder(str(path), "unreadable-record", CLEAN_COMMAND))
    for name, record in readable.items():
        if isinstance(record.get("zone"), str):
            zones.add(record["zone"])
        state = _state(name, record)
        tree = record["tree"]
        if not state or not is_dir(tree):
            continue
        rows.add(DirtyFolder(tree, f"on-disk-after-{state}", CLEAN_COMMAND))
        rows.update(_build_rows(is_dir, git, tree, record.get("paths")))
    kept = _kept(files, team_root, zones)
    return DirtyScan(
        tuple(sorted(
            (row for row in rows if normpath(row.folder) not in kept),
            key=lambda row: (row.folder, row.why),
        )),
        tuple(sorted(unreadable)),
        tuple(_unreadable_zones(unreadable, unreadable_paths)),
    )
