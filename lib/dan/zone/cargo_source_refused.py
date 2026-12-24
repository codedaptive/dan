import sys
from pathlib import Path

from dan.zone.cargo_unit_pointer import cargo_unit_pointer
from dan.zone.package_of import package_of
from dan.zone.refused_text import refused_text


def cargo_source_refused(root: Path, target: str, group: str, *, ports) -> None:
    parent = Path(target).parent
    package = package_of(root, parent.as_posix(), ports=ports)
    if package is None or not ports.files.exists(package / "Cargo.toml"):
        print(refused_text(f"No crate folder below the worktree root holds {target}, "
                           "so test-one runs no test for it."), file=sys.stderr)
        return
    if group != "unit" and ports.files.resolve(root / parent) == package / "tests":
        reason = f"Rust tests run only in the unit group, so {group} has no run for {target}."
    else:
        reason = f"{target} is not a crate's tests/<stem>.rs, so it runs no test of its own."
    action = cargo_unit_pointer(root, package, ports=ports)
    if action is None:
        action = f"{package.relative_to(ports.files.resolve(root)).as_posix()} has no tests/<stem>.rs to run."
    print(refused_text(f"{reason} {action}"), file=sys.stderr)
