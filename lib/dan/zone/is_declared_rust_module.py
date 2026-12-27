from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.cargo_test_targets import cargo_test_targets
from dan.zone.is_rust_identifier import is_rust_identifier
from dan.zone.is_sibling_rust_root import is_sibling_rust_root
from dan.zone.ports import Ports
from dan.zone.storage import is_file


def is_declared_rust_module(path: Path, rust_target: Path, *, ports: Ports) -> bool:
    if ports.env.get(env_name("CODETEAM_TEST_ONE_RUST_MODULES")) != "1" or path.suffix != ".rs":
        return False
    rel = path.relative_to(rust_target)
    if rel.parts in (("main.rs",), ("mod.rs",)):
        return False
    if not all(is_rust_identifier(part) for part in rel.with_suffix("").parts):
        return False
    if not (is_file(rust_target / "main.rs", ports=ports)
            or is_sibling_rust_root(rust_target, ports=ports)):
        return False
    crate = rust_target.parent.parent
    return not any(ports.files.resolve(crate / p) == path for p in cargo_test_targets(crate, ports=ports))
