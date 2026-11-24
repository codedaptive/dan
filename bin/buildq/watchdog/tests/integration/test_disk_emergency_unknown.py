"""Unknown free space leaves a real scratch cache untouched and never calls fake tmutil."""

import pytest


@pytest.mark.parametrize("free", [None], ids=["free-space-unknown"])
def test_disk_emergency(free, watchdog, tmp_path, tmutil, capsys):
    wd, _ = watchdog
    cache, sccache, trash = (tmp_path / name for name in ("cache", "sccache", "trash"))
    for version in ("v1.53", "v1.54"):
        (cache / version).mkdir(parents=True)
    sccache.mkdir()

    lines = wd.disk_emergency(free=lambda: free, cache=cache, sccache=sccache, trash=trash)

    assert lines == []
    assert "disk emergency: free space unknown; skipped" in capsys.readouterr().out
    assert not tmutil.exists() or not tmutil.read_text()
    assert sorted(path.name for path in cache.iterdir()) == ["v1.53", "v1.54"]
    assert not trash.exists()
