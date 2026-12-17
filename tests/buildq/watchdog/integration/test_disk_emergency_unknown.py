# codechi:test zit
"""Unknown free space leaves a real scratch cache untouched and never calls fake tmutil."""
import pytest
from dan.buildq.watchdog.disk_emergency import disk_emergency


@pytest.mark.parametrize("free", [None], ids=["free-space-unknown"])
def test_disk_emergency(free, ports, tmp_path, capsys):
    cache, sccache, trash = (tmp_path / name for name in ("cache", "sccache", "trash"))
    for version in ("v1.53", "v1.54"):
        ports.files.ensure_folder(cache / version)
    ports.files.ensure_folder(sccache)

    lines = disk_emergency(ports, free=lambda: free, cache=cache, sccache=sccache, trash=trash)

    assert lines == []
    assert "disk emergency: free space unknown; skipped" in capsys.readouterr().out
    assert not ports.proc.processes
    assert sorted(path.name for path in ports.files.glob(cache, "*")) == ["v1.53", "v1.54"]
    assert not ports.files.exists(trash)
