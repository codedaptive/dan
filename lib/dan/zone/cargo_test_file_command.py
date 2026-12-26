import shlex
from functools import partial
from pathlib import Path

from dan.zone.cargo_test_targets import cargo_test_targets
from dan.zone.package_of import package_of
from dan.zone.storage import is_file, walk


def _tests_folder_and_stem(target: Path, landing: bool) -> tuple[Path, str] | None:
    if target.suffix == ".rs" and target.parent.name == "tests":
        return target.parent, target.stem
    if landing and target.name == "main.rs" and target.parent.parent.name == "tests":
        return target.parent.parent, target.parent.name
    return None


def _test_name(root: Path, target: Path, crate: Path, landing: bool, *, ports) -> str | None:
    if landing:
        file = ports.files.resolve(root / target)
        for path, name in cargo_test_targets(crate, ports=ports).items():
            if ports.files.resolve(crate / path) == file:
                return name
    found = _tests_folder_and_stem(target, landing)
    if found and ports.files.resolve(root / found[0]) == crate / "tests":
        return found[1]
    return None


def _own_package(crate: Path, *, ports) -> str | None:
    packages = ports.rules.cargo_package_folders(
        crate, walk=partial(walk, ports=ports), is_file=partial(is_file, ports=ports), read=ports.files.read_text)
    for name, folders in (packages or {}).items():
        if name and "." in (folders if isinstance(folders, tuple) else (folders,)):
            return name
    return None


def _filter_args(selector: str | None) -> list[str]:
    try:
        words = shlex.split(selector or "")
    except ValueError:
        words = selector.split()
    return ["--", *words] if len(words) > 1 else words


def cargo_test_file_command(root: Path, target: Path, *, selector: str | None = None, landing: bool = False,
                            ports) -> list[str] | None:
    found = _tests_folder_and_stem(target, landing)
    if found is None and not landing:
        return None
    folder = found[0] if found else target.parent
    base = ports.files.resolve(root)
    crate = package_of(root, folder.as_posix(), ports=ports) or (base if landing else None)
    if crate is None or not crate.is_relative_to(base):
        return None
    test = _test_name(root, target, crate, landing, ports=ports)
    if test is None:
        return None
    package = _own_package(crate, ports=ports)
    if package is None:
        return None
    return [str(ports.root / "bin/cargo"), "test",
            "--manifest-path", (crate.relative_to(base) / "Cargo.toml").as_posix(),
            "-p", package, "--test", test, *_filter_args(selector)]
