# codechi:test zut
import pytest

from dan.fakes.git import FakeGit
from dan.paths.write_excluded import write_excluded


@pytest.mark.parametrize(
    "initial, lines, mark, expected, changed",
    [
        pytest.param(None, ["/a", "/b"], "m", "# m\n/a\n/b\n", True, id="absent"),
        pytest.param("/a\n/b\n", ["/a", "/b"], None, "/a\n/b\n", False, id="already-present"),
        pytest.param("/a\n", ["/a", "/b", "/b"], None, "/a\n/b\n", True, id="missing-line"),
    ],
)
def test_write_excluded(tmp_path, shared_files, initial, lines, mark, expected, changed):
    root = tmp_path / "repo"
    path = root / ".git/info/exclude"
    git = FakeGit(shared_files.clock, files=shared_files)
    git.init(str(root))
    if initial is not None:
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, initial)
        before = shared_files.info(path)
        shared_files.clock.sleep(1)

    assert write_excluded(shared_files, git, root, lines, mark) is changed
    assert shared_files.read_text(path) == expected
    if not changed:
        assert shared_files.info(path) == before


def test_write_excluded_linked_worktree(tmp_path, shared_files):
    root = tmp_path / "repo"
    worktree = tmp_path / "linked"
    git = FakeGit(shared_files.clock, files=shared_files)
    git.init(str(root))
    git.commit(str(root), "initial", allow_empty=True)
    git.add_worktree(str(root), str(worktree), "HEAD", detached=True)

    assert write_excluded(shared_files, git, worktree, ["/a"]) is True
    assert shared_files.read_text(root / ".git/info/exclude") == "/a\n"
    assert not shared_files.exists(root / ".git/worktrees/linked/info/exclude")
