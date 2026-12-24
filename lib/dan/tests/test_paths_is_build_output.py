# codechi:test zut
import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.git import FakeGit
from dan.paths.is_build_output import is_build_output


@pytest.mark.parametrize("rel,tracked,untracked,expected", [
    pytest.param("target", (), (), True, id="target-empty"),
    pytest.param("cargo-target", (), (), True, id="cargo-target-empty"),
    pytest.param(".build", (), (), True, id="dot-build-empty"),
    pytest.param("DerivedData", (), (), True, id="derived-data-empty"),
    pytest.param("node_modules", (), (), True, id="node-modules-empty"),
    pytest.param("__pycache__", (), (), True, id="pycache-empty"),
    pytest.param(".pytest_cache", (), (), True, id="pytest-cache-empty"),
    pytest.param("target", ("target/tracked.txt",), (), False, id="target-tracked"),
    pytest.param("src", (), (), False, id="source-empty"),
    pytest.param("pkg/target", (), (), True, id="nested-target-empty"),
    pytest.param("pkg/target", ("pkg/target/tracked.txt",), (), False, id="nested-target-tracked"),
    pytest.param("target", (), ("target/untracked.txt",), True, id="target-untracked"),
    pytest.param("app/[slug]/target", ("app/[slug]/target/tracked.txt",), (), False, id="bracketed-parent-tracked"),
    pytest.param(":app/target", (":app/target/tracked.txt",), (), False, id="colon-parent-tracked"),
])
def test_is_build_output(rel, tracked, untracked, expected):
    git = FakeGit(FakeClock())
    git.init("/t/repo")
    for path in tracked:
        git.working("/t/repo").files[path] = b"tracked"
    if tracked:
        git.stage("/t/repo", tracked)
    for path in untracked:
        git.working("/t/repo").files[path] = b"untracked"
    assert is_build_output(git, "/t/repo", rel) is expected
