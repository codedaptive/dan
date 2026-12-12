from pathlib import Path

from codeteam_cargo_folders import cargo_package_folders
from zone_tool.package_of import package_of


def cargo_test_file_command(root: Path, target: Path) -> list[str] | None:
    if target.suffix != ".rs" or target.parent.name != "tests":
        return None
    crate = package_of(root, target.parent.as_posix())
    if crate is None or (root / target.parent).resolve() != crate / "tests":
        return None
    for name, folder in (cargo_package_folders(crate) or {}).items():
        if folder == "." and name:
            return [str(Path(__file__).resolve().parents[2] / "bin/cargo"), "test",
                    "--manifest-path", (crate.relative_to(root.resolve()) / "Cargo.toml").as_posix(),
                    "-p", name, "--test", target.stem]
    return None
