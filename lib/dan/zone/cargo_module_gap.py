from pathlib import Path
from typing import Literal, overload

from dan.zone.cargo_declares_module import cargo_declares_module
from dan.zone.cargo_target_filter import cargo_target_filter
from dan.zone.is_rust_identifier import is_rust_identifier
from dan.zone.storage import is_file


_Gap = tuple[Path, str, Path]
_Target = tuple[str, str]


def _owning_root(crate: Path, folder: Path, targets: dict[str, str], *, ports) -> tuple[Path, str] | None:
    main = folder / "main.rs"
    if is_file(crate / main, ports=ports):
        return crate / main, targets.get(main.as_posix(), folder.name)
    for path, name in targets.items():
        if Path(path).parent == folder and is_file(crate / path, ports=ports):
            return crate / path, name
    return None


def _chain_gap(root: Path, segments: tuple[str, ...], *, ports) -> _Gap | None:
    source = root
    for index, segment in enumerate(segments):
        if index:
            parent = root.parent.joinpath(*segments[:index])
            source = parent / "mod.rs"
            if not is_file(source, ports=ports):
                source = parent.with_suffix(".rs")
        try:
            text = ports.files.read_text(source)
        except OSError:
            return root, segment, source
        if not cargo_declares_module(text, segment, inline=index < len(segments) - 1):
            return root, segment, source
    return None


@overload
def cargo_module_gap(crate: Path, relative: Path, targets: dict[str, str], *, ports,
                     return_target: Literal[False] = False) -> _Gap | None: ...


@overload
def cargo_module_gap(crate: Path, relative: Path, targets: dict[str, str], *, ports,
                     return_target: Literal[True]) -> _Target | None: ...


def cargo_module_gap(crate: Path, relative: Path, targets: dict[str, str], *, ports,
                     return_target: bool = False) -> _Gap | _Target | None:
    found = cargo_target_filter(relative.as_posix())
    if not found or not found[1]:
        return None
    folder, prefix = found
    segments = relative.with_suffix("").parts[2:]
    if not all(is_rust_identifier(part) for part in segments):
        return None
    owner = _owning_root(crate, Path(folder), targets, ports=ports)
    if owner is None:
        return None
    root, name = owner
    if segments[-1] == "mod":
        segments = segments[:-1]
    gap = _chain_gap(root, segments, ports=ports)
    if return_target:
        return (name, prefix) if gap is None else None
    return gap
