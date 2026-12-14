"""A temporary widening and narrowing leaves the request's own inputs unchanged."""
import json
from pathlib import Path

from dan.program.zone import zone_ports
from dan.zone.widen_request import widen_needed, widen_state


def test_widen_needed_after_narrow(wuji_request, monkeypatch, tmp_path):
    folder = wuji_request.folder
    # Neither installed tool is discoverable through this PATH. Wuji may itself call system Git.
    stub = tmp_path / "stub"
    stub.mkdir()
    monkeypatch.setenv("PATH", f"{stub}:/usr/bin:/bin")
    ports = zone_ports()
    assert ports.wuji.binary == str(tmp_path / ".local/bin/ccwuji")
    assert ports.wuji_git.executable == "/opt/homebrew/bin/git"
    assert "pkg/a.py" in ports.wuji_git.tree(str(folder), "@")
    assert "pkg" in ports.wuji_git.sparse_paths(str(folder))
    land = folder.parents[2] / "land" / "wo" / "r1.json"
    land.parent.mkdir(parents=True)
    land.write_text(json.dumps({"base": ports.git.resolve(str(folder))}))
    state = widen_state(folder, ports=ports)
    assert state is not None
    record, now = state
    assert now is not None
    assert record.resolve().parent == Path(ports.git.git_dir(str(folder))).resolve()
    record.write_text(json.dumps(now))

    ports.wuji.widen(folder, ("docs",))
    ports.wuji.narrow(folder)
    assert widen_needed(widen_state(folder, ports=ports), ports=ports) is False
    (folder / "pkg" / "a.py").write_text("own change\n")
    assert widen_needed(widen_state(folder, ports=ports), ports=ports) is True
