import sys
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.failures.read_faults import read_faults
from dan.model.fault_record import FaultRecord
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.ports.files import is_file
from dan.zone.cargo_unit_pointer import cargo_unit_pointer
from dan.zone.refused_text import refused_text


def _record_landing_fault(root: Path, crate: Path, *, ports) -> None:
    if not any(is_file(ports.files, test) for test in ports.files.glob(crate / "tests", "*.rs")):
        return
    base = ports.files.resolve(root)
    name = crate.relative_to(base).as_posix() if crate.is_relative_to(base) else str(crate)
    if crate == base:
        name = base.name
    fault = FaultRecord(ports.clock.now(), "zone-tool", "0",
                        f"landing of {ports.git.resolve(str(root), 'HEAD', short=12)}: "
                        f"in-crate integration tests of {name} are not planned", str(crate), 0)
    stored = parse_fault_line(format_fault_line(fault))
    path = fault_log_path(ports.home)
    if stored is not None and any(record.folder == stored.folder and record.reason == stored.reason
                                  for record in read_faults(ports.files, path, 0, float("inf"))):
        return
    append_fault(ports.files, ports.clock, path, tool=fault.tool, version=fault.version,
                 reason=fault.reason, folder=fault.folder, minutes_lost=fault.minutes_lost)


def cargo_folder_refused(root: Path, target: str, group: str, *, ports) -> bool:
    if group == "unit" or not ports.files.exists(root / target / "Cargo.toml"):
        return False
    crate = ports.files.resolve(root / target)
    if ports.env.get(env_name("CODETEAM_LANDING")) == "1":
        _record_landing_fault(root, crate, ports=ports)
        return False
    rel = crate.relative_to(ports.files.resolve(root)).as_posix()
    action = cargo_unit_pointer(root, crate, ports=ports)
    if action is None:
        action = f"There is no Rust test to run in {rel} under the unit group either."
    print(refused_text(f"{group} has no run for {rel}, since Rust tests run only in the unit group. {action}"),
          file=sys.stderr)
    return True
