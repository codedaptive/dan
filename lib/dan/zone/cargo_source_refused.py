import sys
from pathlib import Path

from dan.zone.cargo_module_gap import cargo_module_gap
from dan.zone.cargo_outside_worktree import cargo_outside_worktree
from dan.zone.cargo_test_targets import cargo_test_targets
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
    base = ports.files.resolve(root)
    if not package.is_relative_to(base):
        print(cargo_outside_worktree(target, package, base), file=sys.stderr)
        return
    folder = ports.files.resolve(root / parent)
    reason = f"{target} is not a crate's tests/<stem>.rs, so it runs no test of its own."
    if group != "unit" and folder == package / "tests":
        reason = f"{group} has no run for {target}, since Rust tests run only in the unit group."
    elif package / "tests" in folder.parents:
        relative = folder.relative_to(package) / Path(target).name
        targets = cargo_test_targets(package, ports=ports)
        if relative.as_posix() not in targets and (gap := cargo_module_gap(package, relative, targets, ports=ports)):
            owner, segment, source = gap
            reason = (f"{target} is not declared in the module chain rooted at {owner.relative_to(base).as_posix()}. "
                      f"Add `mod {segment};` to {source.relative_to(base).as_posix()}.")
    action = cargo_unit_pointer(root, package, ports=ports)
    if action is None:
        action = f"{package.relative_to(base).as_posix()} has no tests/<stem>.rs to run."
    print(refused_text(f"{reason} {action}"), file=sys.stderr)
