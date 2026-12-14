from functools import partial
from pathlib import Path

from dan.zone.package_of import package_of
from dan.zone.storage import is_file, walk


def cargo_test_file_command(root: Path, target: Path, *, ports) -> list[str] | None:
    if target.suffix != ".rs" or target.parent.name != "tests":
        return None
    crate = package_of(root, target.parent.as_posix(), ports=ports)
    if crate is None or ports.files.resolve(root / target.parent) != crate / "tests":
        return None
    packages = ports.rules.cargo_package_folders(
        crate, walk=partial(walk, ports=ports), is_file=partial(is_file, ports=ports), read=ports.files.read_text)
    for name, folder in (packages or {}).items():
        if folder == "." and name:
            return [str(ports.root / "bin/cargo"), "test",
                    "--manifest-path", (crate.relative_to(ports.files.resolve(root)) / "Cargo.toml").as_posix(),
                    "-p", name, "--test", target.stem]
    return None
