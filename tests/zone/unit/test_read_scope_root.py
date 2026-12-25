# codechi:test zut
import pytest
from dan.zone.read_scope_root import read_scope_root


@pytest.mark.parametrize("scope,expected", [
    pytest.param("Kit/Catalog/tests", "Kit/Catalog", id="python-child"),
    pytest.param("Kit/Sources/Kit", "Kit", id="swift-parent"),
])
def test_read_scope_root(package_tree, scope, expected):
    assert read_scope_root(package_tree.cwd, scope, ports=package_tree) == package_tree.files.resolve(package_tree.cwd / expected)
