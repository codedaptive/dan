from pathlib import Path

from codeteam_disk_free import disk_free_gib


def test_disk_free_gib_on_worktree():
    result = disk_free_gib(Path(__file__).resolve().parents[3])
    assert isinstance(result, float)
    assert result > 0
