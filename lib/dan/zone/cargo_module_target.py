from pathlib import Path

from dan.zone.cargo_module_gap import cargo_module_gap


def cargo_module_target(crate: Path, relative: Path, targets: dict[str, str], *, ports) -> tuple[str, str] | None:
    match relative.parts:
        case ("tests", folder, "main.rs"):
            return folder, ""
    return cargo_module_gap(crate, relative, targets, ports=ports, return_target=True)
