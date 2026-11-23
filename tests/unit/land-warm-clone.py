#!/opt/homebrew/bin/python3 -u
"""wo-cut's warm clone copies only build folders lanes build into, never land/itest's own target/ (tessera #3905,
2026-11-12: each new tree got a 30 GB target/ no lane used)."""
import importlib
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_warm")


@pytest.mark.parametrize(
    "sources,folder_dirs,fail,expected,absent",
    [
        pytest.param(
            {"DerivedData/a.txt": b"derived", "cargo-target/debug/b.txt": b"cargo",
             "target/c.txt": b"target", ".codegraph/codegraph.db": b"index"},
            True, False, {"DerivedData/a.txt": b"derived", "cargo-target/debug/b.txt": b"cargo"},
            ("target", ".codegraph"), id="folder-build-output"),
        pytest.param(
            {"target/c.txt": b"target", "cargo-target/b.txt": b"cargo", ".build/a.txt": b"build"},
            False, False, {"cargo-target/b.txt": b"cargo", ".build/a.txt": b"build"},
            ("target",), id="default-build-output"),
        pytest.param(
            {"cargo-target/debug/b.txt": b"cargo"}, True, False,
            {"cargo-target/debug/b.txt": b"cargo"}, ("DerivedData",), id="folder-missing-derived-data"),
        pytest.param(
            {"DerivedData/a.txt": b"derived"}, True, True, {}, ("DerivedData",), id="folder-failed-clone"),
        pytest.param(
            {"cargo-target/b.txt": b"cargo"}, False, True, {}, ("cargo-target",), id="default-failed-clone"),
    ],
)
def test_warm_clone_clones_only_named_dirs_and_removes_failed_clones(
    tmp_path, capsys, sources, folder_dirs, fail, expected, absent
):
    src, dest = tmp_path / "itest", tmp_path / "wo"
    for name, content in sources.items():
        path = src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    dest.mkdir()
    assert cl.FOLDER_WARM_DIRS == ("DerivedData", "cargo-target")

    def partial_clone(source, target, flags):
        path = Path(os.fsdecode(target))
        path.mkdir()
        (path / "partial").write_bytes(b"partial")
        return -1

    if fail:
        clonefile = Mock(side_effect=partial_clone)
        with patch.object(cl.ctypes, "CDLL", return_value=SimpleNamespace(clonefile=clonefile)), \
                patch.object(cl.subprocess, "run") as run:
            if folder_dirs:
                cl.warm_clone(src, dest, cl.FOLDER_WARM_DIRS)
            else:
                cl.warm_clone(src, dest)
        clonefile.assert_called_once()
        run.assert_not_called()
    elif folder_dirs:
        cl.warm_clone(src, dest, cl.FOLDER_WARM_DIRS)
    else:
        cl.warm_clone(src, dest)

    for name, content in expected.items():
        assert (dest / name).read_bytes() == content
    for name in absent:
        assert not (dest / name).exists()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_an_idle_tree_with_only_target_still_counts_as_build_output():
    assert "target" in cl.BUILD_OUTPUT_DIRS and "target" not in cl.WARM_DIRS


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
