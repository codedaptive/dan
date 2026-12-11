import importlib
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

cl = setup.load_entry("cl_clone_build_output")


@pytest.mark.parametrize(
    "mode, files, expected, same_mtime",
    [
        pytest.param("real", {"DerivedData/a.txt": b"derived", "cargo-target/debug/b.txt": b"cargo",
                              "target/c.txt": b"target", ".codegraph/codegraph.db": b"index"},
                     {"DerivedData/a.txt": b"derived", "cargo-target/debug/b.txt": b"cargo"}, None, id="both-build-outputs"),
        pytest.param("real", {"cargo-target/debug/b.txt": b"cargo"},
                     {"cargo-target/debug/b.txt": b"cargo"}, None, id="cargo-only"),
        pytest.param("failure", {"DerivedData/a.txt": b"derived"}, {}, None, id="clone-fails"),
        pytest.param("unavailable", {"DerivedData/a.txt": b"derived"}, {}, None, id="clonefile-unavailable"),
        pytest.param("real", {"cargo-target/a": b"build"},
                     {"cargo-target/a": b"build", "same": b"same", "changed": b"new"},
                     1_600_000_000_123_456_789, id="mtime-success"),
        pytest.param("failure", {"DerivedData/a": b"build"}, {"same": b"same", "changed": b"new"},
                     1_700_000_000_123_456_789, id="mtime-clone-fails"),
    ],
)
def test_clone_build_output(tmp_path, monkeypatch, capsys, mode, files, expected, same_mtime):
    zone_folder = tmp_path / "zone"
    folder = tmp_path / "request"
    zone_folder.mkdir()
    folder.mkdir()
    for name, contents in files.items():
        path = zone_folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
    if same_mtime is not None:
        for root, mtime in ((zone_folder, 1_600_000_000_123_456_789), (folder, 1_700_000_000_123_456_789)):
            for name, contents in (("same", b"same"), ("changed", b"old" if root == zone_folder else b"new")):
                path = root / name
                path.write_bytes(contents)
                os.utime(path, ns=(mtime, mtime))

    if mode == "failure":
        def clonefile(src, dst, flags):
            partial = Path(os.fsdecode(dst))
            partial.mkdir()
            (partial / "partial.txt").write_bytes(b"partial")
            return -1

        monkeypatch.setattr(cl.ctypes, "CDLL", Mock(return_value=SimpleNamespace(clonefile=clonefile)))
        run = Mock()
        monkeypatch.setattr(cl.subprocess, "run", run)
    elif mode == "unavailable":
        monkeypatch.setattr(cl.ctypes, "CDLL", Mock(side_effect=OSError("no clonefile")))

    assert cl.clone_build_output(zone_folder, folder) is None
    assert {str(path.relative_to(folder)): path.read_bytes() for path in folder.rglob("*") if path.is_file()} == expected
    for name in ("DerivedData", "cargo-target"):
        if not any(path.startswith(f"{name}/") for path in expected):
            assert not (folder / name).exists()
    assert not (folder / "target").exists()
    assert not (folder / ".codegraph").exists()
    if same_mtime is not None:
        assert (folder / "changed").stat().st_mtime_ns == 1_700_000_000_123_456_789
        assert (folder / "same").stat().st_mtime_ns == same_mtime
    if mode == "failure":
        run.assert_not_called()
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == ""
