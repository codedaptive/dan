import sys
from functools import partial
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.cargo_outside_worktree import cargo_outside_worktree
from dan.zone.cargo_test_targets import cargo_test_targets
from dan.zone.refused_text import refused_text
from dan.zone.storage import is_file, matches, walk


def cargo_landing_runs(root: Path, target: str, group: str, *, ports) -> list[tuple[str, str]] | None:
    if (group == "unit" or ports.env.get(env_name("CODETEAM_LANDING")) != "1"
            or not ports.files.exists(root / target / "Cargo.toml")):
        return []
    base = ports.files.resolve(root)
    crate = ports.files.resolve(root / target)
    if not crate.is_relative_to(base):
        print(cargo_outside_worktree(target, crate, base), file=sys.stderr)
        return None
    packages = ports.rules.cargo_package_folders(
        crate, walk=partial(walk, ports=ports), is_file=partial(is_file, ports=ports), read=ports.files.read_text)
    folders = {folder for value in (packages or {}).values()
               for folder in (value if isinstance(value, tuple) else (value,))}
    if "." not in folders:
        rel = crate.relative_to(base)
        members = ", ".join(sorted((rel / folder).as_posix() for folder in folders)) or "no member crates"
        print(refused_text(f"{target} is a Cargo workspace with no package of its own, so land runs its member "
                           f"crates as their own DIRs: {members}."), file=sys.stderr)
        return None
    tests = {test for pattern in ("*.rs", "*/main.rs") for test in matches(crate / "tests", pattern, ports=ports)}
    tests |= {crate / path for path in cargo_test_targets(crate, ports=ports)
              if ports.files.resolve(crate / path).is_relative_to(crate)}
    runs = sorted(("cargo", test.relative_to(base).as_posix()) for test in tests if is_file(test, ports=ports))
    if not runs:
        print(refused_text(f"{target} has no integration target (tests/*.rs, tests/<dir>/main.rs or a [[test]] path) "
                           "to run at landing."), file=sys.stderr)
        return None
    return runs
