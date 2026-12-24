# codechi:test zut
import pytest

from dan.buildq.slot.queued_twin import queued_twin
from dan.testing.buildq import child


@pytest.mark.parametrize(
    ("other_folder", "new_folder", "expected"),
    [
        pytest.param("/work/team-x/project/a", "/work/team-x/project/b", None, id="other-folder-not-twin"),
        pytest.param("/work/team-x/project/a", "/work/team-x/project/a", "other.json", id="same-folder-twin"),
        pytest.param(".", ".", None, id="dot-folder-not-twin"),
    ],
)
def test_queued_twin(ports, world, other_folder, new_folder, expected):
    world.put("other", kind="slot", state="queued", worktree="/work/team-x/project",
              command=["cargo", "build"], folder=other_folder, pid=child(ports.proc, 0, 60))
    job = {"kind": "slot", "worktree": "/work/team-x/project",
           "command": ["cargo", "build"], "folder": new_folder}
    assert queued_twin(ports, world.q, job) == (world.q / expected if expected else None)
