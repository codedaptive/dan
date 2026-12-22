import sys
from pathlib import Path

from dan.zone.cargo_unit_pointer import cargo_unit_pointer


def cargo_folder_refused(root: Path, target: str, group: str, *, ports) -> bool:
    if group == "unit" or ports.env.get("CODETEAM_LANDING") == "1":
        return False
    if not ports.files.exists(root / target / "Cargo.toml"):
        return False
    crate = ports.files.resolve(root / target)
    rel = crate.relative_to(ports.files.resolve(root)).as_posix()
    action = cargo_unit_pointer(root, crate, ports=ports)
    if action is None:
        action = f"There is no Rust test to run in {rel} under the unit group either."
    print(f"REFUSED: {group} has no run for {rel}, since Rust tests run only in the unit group. "
          f"{action}", file=sys.stderr)
    return True
