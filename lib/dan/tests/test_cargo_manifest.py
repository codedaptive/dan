# codechi:test zut
import pytest

from dan.testsel.cargo_manifest import manifest_changes


@pytest.mark.parametrize("old_text,new_text,expected", [
    pytest.param(
        '[workspace.dependencies]\nserde = "1.0.1"\n',
        '[workspace.dependencies]\nserde = "1.0.2"\n',
        ({"serde"}, set(), set()), id="deps-only"),
    pytest.param(
        '[workspace.package]\nedition = "2021"\n',
        '[workspace.package]\nedition = "2024"\n',
        (set(), {"edition"}, set()), id="fields-only"),
    pytest.param(
        '[workspace]\n[patch.crates-io]\nfoo = "1"\n',
        '[workspace]\n[patch.crates-io]\nfoo = "2"\n',
        (set(), set(), {"patch.crates-io"}), id="patch-crates-io"),
    pytest.param(
        '[workspace]\nmembers = ["a"]\n',
        '[workspace]\nmembers = ["a", "b"]\n',
        (set(), set(), {"workspace.members"}), id="workspace-members"),
    pytest.param(
        '[package]\nname = "a"\n',
        '[package]\nname = "b"\n',
        (set(), set(), set()), id="no-workspace"),
    pytest.param('[workspace]\n', '[workspace]\nmembers = [', None, id="unreadable-toml"),
])
def test_manifest_changes(old_text, new_text, expected):
    assert manifest_changes(old_text, new_text) == expected
