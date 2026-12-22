import os
import sys
from pathlib import Path

from dan.zone.package_of import package_of


def cargo_source_refused(root: Path, target: str, group: str, *, ports) -> None:
    package = package_of(root, os.path.dirname(target), ports=ports)
    if package is None:
        print(f"REFUSED: {target} is a Rust file with no Cargo.toml above it, so it runs no test.", file=sys.stderr)
        return
    message = (
        f"REFUSED: {target} is not a crate's tests/<stem>.rs, so it runs no test; run its crate: "
        f"make zone-test-one DIR={package.relative_to(ports.files.resolve(root)).as_posix()} GROUP={group}"
    )
    if group != "unit":
        message += f" (in a request folder, {group} tests run at landing)"
    print(f"{message}.", file=sys.stderr)
