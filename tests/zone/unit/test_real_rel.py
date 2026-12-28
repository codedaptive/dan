# codechi:test zut
import pytest

from dan.zone.real_rel import real_rel


@pytest.mark.parametrize("target,expected_path,expected_rel", [
    pytest.param(None, "tree/bin/dan", "bin/dan", id="plain-folder"),
    pytest.param("tree/lib/dan", "tree/lib/dan", "lib/dan", id="symlinked-root"),
    pytest.param("tree/bin/dan", "tree/bin/dan", "bin/dan", id="resolution-error"),
    pytest.param("outside", "tree/bin/dan", "bin/dan", id="outside-tree"),
])
def test_real_rel(zone_ports, tmp_path, target, expected_path, expected_rel):
    files = zone_ports.files
    files.ensure_folder(tmp_path / "tree/bin")
    files.ensure_folder(tmp_path / "tree/lib/dan")
    files.ensure_folder(tmp_path / "outside")
    if target is None:
        files.ensure_folder(tmp_path / "tree/bin/dan")
    else:
        files.symlink(tmp_path / "tree/bin/dan", tmp_path / target)

    assert real_rel(tmp_path / "tree/bin/dan", "bin/dan", ports=zone_ports) == (
        tmp_path / expected_path, expected_rel,
    )
