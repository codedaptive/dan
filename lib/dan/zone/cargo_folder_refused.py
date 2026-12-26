import sys
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.cargo_unit_pointer import cargo_unit_pointer
from dan.zone.refused_text import refused_text


def cargo_folder_refused(root: Path, target: str, group: str, *, ports) -> bool:
    if (group == "unit" or ports.env.get(env_name("CODETEAM_LANDING")) == "1"
            or not ports.files.exists(root / target / "Cargo.toml")):
        return False
    base = ports.files.resolve(root)
    crate = ports.files.resolve(root / target)
    if not crate.is_relative_to(base):
        print(refused_text(f"{target} resolves to {crate}, outside the worktree {base}, "
                           "so test-one runs no test for it."), file=sys.stderr)
        return True
    rel = crate.relative_to(base).as_posix()
    action = cargo_unit_pointer(root, crate, ports=ports)
    if action is None:
        action = f"There is no Rust test to run in {rel} under the unit group either."
    print(refused_text(f"{group} has no run for {rel}, since Rust tests run only in the unit group. {action}"),
          file=sys.stderr)
    return True
