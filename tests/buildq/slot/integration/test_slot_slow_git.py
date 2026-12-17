# codechi:test zit
import pytest
from dan.buildq.slot.admission import warm_lock
from dan.buildq.slot.worktree import build_worktree


@pytest.mark.parametrize(
    "function,expected",
    [
        (build_worktree, "worktree"),
        (warm_lock, "worktree/.git/codeteam-warm.lock"),
    ],
)
def test_slot_slow_git(ports, tmp_path, function, expected):
    ports.cwd = tmp_path / "worktree"
    ports.git.init(str(ports.cwd))
    ports.files.ensure_folder(ports.cwd / ".git")
    ports.files.append(ports.cwd / ".git/codeteam-warm.lock", b"")
    assert function(ports) == str(tmp_path / expected)
