# codechi:test zut
"""Package attribution for nested manifests."""
import pytest

from dan.testing.zone import Checkout
from dan.zone.group_ran_none import group_ran_none
from dan.zone.package_of import package_of


@pytest.mark.parametrize("tracked,untracked,folder,expected", [
    pytest.param(("kit/Package.swift", "kit/py/pyproject.toml"), (), "kit/py/src", "kit/py",
                 id="swift-python-child"),
    pytest.param(("kit/Package.swift", "kit/py/pyproject.toml"), (), "kit/Sources", "kit",
                 id="swift-parent-dir"),
    pytest.param(("tools/pyproject.toml",), (), "tools/sub", None, id="pyproject-only"),
    pytest.param(("kit/Package.swift",), ("kit/py/pyproject.toml",), "kit/py", "kit",
                 id="untracked-python-child"),
    pytest.param(("kit/Package.swift", "kit/inner/Package.swift"), (), "kit/inner/Sources", "kit/inner",
                 id="swift-in-swift"),
    pytest.param(("Package.swift", "py/pyproject.toml"), (), "py/src", "py", id="root-swift-python-child"),
    pytest.param(("kit/Package.swift", "kit/tools/py/pyproject.toml"), (), "kit/tools/py/src", "kit",
                 id="deep-python-under-swift"),
])
def test_package_of(zone_ports, tmp_path, tracked, untracked, folder, expected):
    checkout = Checkout(zone_ports, dict.fromkeys(tracked, ""))
    for name in untracked:
        checkout.write(name, "")
    checkout.write(f"{folder}/source", "")
    assert package_of(tmp_path, folder, ports=zone_ports) == (
        zone_ports.files.resolve(tmp_path) / expected if expected is not None else None
    )


@pytest.mark.parametrize("parent", [pytest.param("kit", id="nested-parent"), pytest.param("", id="root-parent")])
def test_group_ran_none(zone_ports, tmp_path, parent):
    prefix = f"{parent}/" if parent else ""
    tree = {
        f"{prefix}Package.swift": 'let package = Package(name: "Kit", targets: '
                                  '[.testTarget(name: "KitIntegrationTests", path: "Tests/Integration")])\n',
        f"{prefix}py/pyproject.toml": '[project]\nname = "kpy"\n',
        f"{prefix}py/src/m.py": "x = 1\n",
    }
    Checkout(zone_ports, tree)
    assert group_ran_none(tmp_path, f"{prefix}py/src", "integration", [], ports=zone_ports) is None
