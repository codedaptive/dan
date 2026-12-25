# codechi:test zut
import pytest

from dan.paths.build_output_dirs import BUILD_OUTPUT_DIRS
from dan.paths.tracked_output import tracked_output


@pytest.mark.parametrize("folder, paths, expected", [
    pytest.param("target", ["target/keep.txt"], True, id="tracked-file"),
    pytest.param("target", ["target"], True, id="tracked-folder"),
    pytest.param("target", [], False, id="untracked-only"),
    pytest.param("target", None, True, id="git-cannot-say"),
    pytest.param("target", ["targets/x.txt"], False, id="sibling-prefix"),
    pytest.param("app/.build", ["app/.build/a"], True, id="nested-folder"),
])
def test_tracked_output(folder, paths, expected):
    calls = []

    def ls_files(name):
        calls.append(name)
        return paths

    assert tracked_output(folder, ls_files) is expected
    assert calls == [folder]


@pytest.mark.parametrize("folder", [
    "cargo-target", "target", ".build", "DerivedData", "node_modules",
])
def test_build_output_dirs(folder):
    assert BUILD_OUTPUT_DIRS == ("cargo-target", "target", ".build", "DerivedData", "node_modules")
    assert tracked_output(folder, lambda name: []) is False
