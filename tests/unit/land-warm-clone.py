#!/opt/homebrew/bin/python3 -u
"""wo-cut's warm clone copies only build folders lanes build into, never land/itest's own target/ (tessera #3905,
2026-11-12: each new tree got a 30 GB target/ no lane used)."""
import importlib
from types import SimpleNamespace
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_warm")


@pytest.mark.parametrize(
    "sources,folder_dirs,returncode,expected",
    [
        pytest.param(("target", "cargo-target", ".build"), False, 0,
                     ("cargo-target", ".build"), id="default-build-output"),
        pytest.param(("DerivedData", "cargo-target", "target", ".codegraph"), True, 0,
                     ("DerivedData", "cargo-target"), id="folder-build-output"),
        pytest.param(("cargo-target",), True, 0, ("cargo-target",), id="folder-missing-derived-data"),
        pytest.param(("DerivedData",), True, 1, ("DerivedData",), id="folder-failed-clone"),
        pytest.param(("cargo-target",), False, 1, ("cargo-target",), id="default-failed-clone"),
    ],
)
def test_target_is_not_cloned_and_cargo_target_is(tmp_path, capsys, sources, folder_dirs, returncode, expected):
    src, dest = tmp_path / "itest", tmp_path / "wo"
    for name in sources:
        (src / name).mkdir(parents=True)
    dest.mkdir()

    def cp(argv, **kwargs):
        if returncode:
            target = dest / expected[0]
            target.mkdir()
            (target / "partial").write_text("partial")
        return SimpleNamespace(returncode=returncode)

    with patch.object(cl.subprocess, "run", side_effect=cp) as run:
        if folder_dirs:
            assert cl.FOLDER_WARM_DIRS == ("DerivedData", "cargo-target")
            cl.warm_clone(src, dest, cl.FOLDER_WARM_DIRS)
        else:
            cl.warm_clone(src, dest)

    assert [call.args[0] for call in run.call_args_list] == [
        ["cp", "-c", "-R", str(src / name), str(dest / name)] for name in expected
    ]
    if returncode:
        assert not (dest / expected[0]).exists()
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == ""


def test_an_idle_tree_with_only_target_still_counts_as_build_output():
    assert "target" in cl.BUILD_OUTPUT_DIRS and "target" not in cl.WARM_DIRS


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
