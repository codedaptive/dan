"""codeteam_jj's default locks, taken for real.

These tests take a real fcntl.flock on a real lock file, which makes them integration tests (rule 11), not unit
tests. jj itself is a fake runner.
"""

import fcntl
import os
from types import SimpleNamespace

import pytest

import codeteam_jj as jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def assert_held(path):
    with path.open("a") as other:
        with pytest.raises(BlockingIOError):
            fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def assert_free(path):
    with path.open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(other.fileno(), fcntl.LOCK_UN)


@pytest.mark.parametrize("fail", [False, True], ids=["added", "sparse-fails"])
def test_add_zone_folder_holds_the_folder_add_lock_and_releases_it(tmp_path, fail):
    (tmp_path / ".jj").mkdir()
    (tmp_path / "settings.toml").write_text("")
    lock_path = tmp_path / ".jj" / "codeteam-folder-add.lock"
    folder = tmp_path / "folder"
    calls = []

    def run(argv, **kwargs):
        calls.append((argv[3:], kwargs["cwd"]))
        if argv[3] == "--version":
            return SimpleNamespace(returncode=0, stdout="jj 0.47.1\n", stderr="")
        assert_held(lock_path)
        return SimpleNamespace(returncode=7 if fail and argv[3] == "sparse" else 0, stdout="", stderr="failed")

    if fail:
        with pytest.raises(jj.JjError):
            jj.add_zone_folder(tmp_path, folder, "name", "zone", ["src"], config=tmp_path / "settings.toml", run=run)
    else:
        assert jj.add_zone_folder(tmp_path, folder, "name", "zone", ["src"], config=tmp_path / "settings.toml", run=run) is None
    assert calls == [
        (["--version"], str(tmp_path)),
        (["workspace", "add", str(folder), "--name", "name", "-r", "zone", "--sparse-patterns", "empty"], str(tmp_path)),
        (["sparse", "set", "--add", "src"], str(folder)),
    ]
    assert_free(lock_path)


def test_zit_lock_default_exclusive_and_released(tmp_path):
    (tmp_path / ".jj").mkdir()
    path = tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock"
    with jj.zit_lock(tmp_path, "team/zone-a"):
        assert_held(path)
    assert_free(path)
