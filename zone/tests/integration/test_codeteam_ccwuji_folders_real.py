"""Real ccwuji diagnostic when a disposable repo deliberately exceeds the free-space floor."""
import subprocess

import pytest


@pytest.mark.parametrize("floor, expected", [
    ("9000000000000000", ['"outcome":"refused"', "under the floor"]),
], ids=["floor-refusal"])
def test_ccwuji_failure_message_carries_answer(ccwuji_sandbox, floor, expected):
    _, _, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("test", ("a", "b"), ("integration", "zone/a"))
    ccwuji(repo, "init", "--floor-bytes", "0", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--require-none", "--actor", "codeteam-land")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
       "--zone", "a=a", "--floor-bytes", floor, "--require-none", "--replace", "--actor", "codeteam-land")
    with pytest.raises(subprocess.CalledProcessError) as error:
        ccwuji(repo, "folder", "zone", "a", str(repo.parent / "zone"), "--actor", "codeteam-land")
    for text in expected:
        assert text in str(error.value)
