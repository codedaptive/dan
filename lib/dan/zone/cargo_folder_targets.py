from pathlib import Path

from dan.zone.cargo_test_targets import cargo_test_targets
from dan.zone.package_of import package_of
from dan.zone.storage import is_file


def cargo_folder_targets(rust_root: Path, folder: Path, *, ports) -> list[Path]:
    if folder.parent.name != "tests" or folder.name == "validation":
        return []
    crate = package_of(rust_root, folder.relative_to(rust_root).as_posix(), ports=ports)
    if (crate is None or crate != ports.files.resolve(folder.parent.parent)
            or not is_file(crate / "Cargo.toml", ports=ports)):
        return []
    names = {"main.rs"} | {Path(path).name for path in cargo_test_targets(crate, ports=ports)
                           if Path(path).parent == Path("tests", folder.name)}
    return [folder / name for name in sorted(names) if is_file(folder / name, ports=ports)]
