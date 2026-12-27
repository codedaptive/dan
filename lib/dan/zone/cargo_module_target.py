import re
from pathlib import Path

from dan.zone.cargo_target_filter import cargo_target_filter
from dan.zone.cargo_declares_module import cargo_declares_module
from dan.zone.storage import is_file


def _owning_root(crate: Path, folder: Path, targets: dict[str, str], *, ports) -> tuple[Path, str] | None:
    main = folder / "main.rs"
    if is_file(crate / main, ports=ports):
        return crate / main, targets.get(main.as_posix(), folder.name)
    for path, name in targets.items():
        if Path(path).parent == folder and is_file(crate / path, ports=ports):
            return crate / path, name
    return None


def _declared_chain(root: Path, segments: tuple[str, ...], *, ports) -> bool:
    source = root
    for index, segment in enumerate(segments):
        if index:
            parent = root.parent.joinpath(*segments[:index])
            source = parent / "mod.rs"
            if not is_file(source, ports=ports):
                source = parent.with_suffix(".rs")
        try:
            if not cargo_declares_module(ports.files.read_text(source), segment):
                return False
        except OSError:
            return False
    return True


def cargo_module_target(crate: Path, relative: Path, targets: dict[str, str], *, ports) -> tuple[str, str] | None:
    found = cargo_target_filter(relative.as_posix())
    if found is None:
        return None
    folder, prefix = found
    if relative == Path(folder) / "main.rs":
        return Path(folder).name, ""
    segments = relative.with_suffix("").parts[2:]
    if not prefix or not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", part) for part in segments):
        return None
    if segments[-1] == "mod":
        segments = segments[:-1]
    owner = _owning_root(crate, Path(folder), targets, ports=ports)
    if owner is None:
        return None
    root, name = owner
    if not _declared_chain(root, segments, ports=ports):
        return None
    return name, prefix
