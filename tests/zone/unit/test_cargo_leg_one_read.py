# codechi:test zut
from pathlib import Path
from unittest.mock import Mock

from dan.zone.cargo_leg import cargo_leg


def test_cargo_leg_one_read(zone_ports, cargo_tree):
    zone_ports.files = Mock(wraps=zone_ports.files)
    rel = "crates/atlas/tests/api"
    assert cargo_leg(cargo_tree / rel, rel, "unit", False, ports=zone_ports) == (
        "cargo", "crates/atlas", ("api",))
    reads = [Path(call.args[0]) for call in zone_ports.files.mock_calls
             if call[0] in ("read_text", "read_bytes") and Path(call.args[0]).name == "Cargo.toml"]
    assert reads == [cargo_tree / "crates/atlas/Cargo.toml"]
