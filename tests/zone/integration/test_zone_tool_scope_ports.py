# codechi:test zit
from dan.zone.scope_dirs import scope_dirs

"""scope_dirs (D509, Orc-Moot #4458): a kit whose Swift never names rust/ gets the scope `<kit>!rust` (D491), at a
dependent's depth 1 too, so a change in its Rust port reaches only the crate's own root."""
import pytest

TREE = {
    "app/Package.swift": 'dependencies: [.package(path: "../kit"), .package(path: "../bridged")]\n',
    "app/Sources/App/main.swift": "print(1)\n",
    "kit/Package.swift": "let package = Package(name: \"Kit\")\n",
    "kit/Sources/Kit/kit.swift": "// the rust/ port is a twin, not linked\npublic let k = 1\n",
    "kit/rust/Cargo.toml": "[package]\nname = \"kit\"\n",
    "bridged/Package.swift": "let package = Package(name: \"Bridged\")\n",
    "bridged/Sources/Bridged/b.swift": 'let lib = "rust/target/libbridged.a"\n',
    "bridged/rust/Cargo.toml": "[package]\nname = \"bridged\"\n",
}


@pytest.mark.parametrize("folder,depth,expected", [
    ("app", 1, ["app", "bridged", "kit!rust", "scripts"]),
    # bridged's Swift names rust/, so bridged comes in whole (its rust/ under it).
    ("app", None, ["app", "bridged", "kit!rust", "scripts"]),
    ("kit", 1, ["kit!rust", "scripts"]),
])
def test_scope_dirs_keeps_an_unused_rust_port_out(zone_ports, tmp_path, folder, depth, expected):
    zone_ports.env["ZONE_SCOPE_ALWAYS"] = "scripts"
    for rel, text in TREE.items():
        zone_ports.files.ensure_folder((tmp_path / rel).parent)
        zone_ports.files.write_atomic(tmp_path / rel, text)
    depth_arg = {} if depth is None else {"depth": depth}
    assert scope_dirs(tmp_path, folder, **depth_arg, ports=zone_ports) == expected
