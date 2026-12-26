from functools import partial
from pathlib import Path

from dan.zone.package_of import package_of
from dan.zone.storage import is_file, walk


def _tests_folder_and_stem(target: Path, landing: bool) -> tuple[Path, str] | None:
    if target.suffix == ".rs" and target.parent.name == "tests":
        return target.parent, target.stem
    if landing and target.name == "main.rs" and target.parent.parent.name == "tests":
        return target.parent.parent, target.parent.name
    return None


def cargo_test_file_command(root: Path, target: Path, *, selector: str | None = None, landing: bool = False,
                            ports) -> list[str] | None:
    found = _tests_folder_and_stem(target, landing)
    if found is None:
        return None
    tests, stem = found
    base = ports.files.resolve(root)
    crate = package_of(root, tests.as_posix(), ports=ports) or (base if landing else None)
    if crate is None or not crate.is_relative_to(base) or ports.files.resolve(root / tests) != crate / "tests":
        return None
    packages = ports.rules.cargo_package_folders(
        crate, walk=partial(walk, ports=ports), is_file=partial(is_file, ports=ports), read=ports.files.read_text)
    for name, folder in (packages or {}).items():
        if folder == "." and name:
            return [str(ports.root / "bin/cargo"), "test",
                    "--manifest-path", (crate.relative_to(base) / "Cargo.toml").as_posix(),
                    "-p", name, "--test", stem, *([selector] if selector else [])]
    return None
