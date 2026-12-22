import pytest

from dan.model.prove_work_remains import prove_work_remains


@pytest.mark.parametrize(
    ("worktree", "expected"),
    [
        (
            "/tmp/wo/a",
            "Work remains in /tmp/wo/a. Run ccjin prove --level <level> there until it no longer exits 5, then submit again.",
        ),
        (
            "wo/shared/x",
            "Work remains in wo/shared/x. Run ccjin prove --level <level> there until it no longer exits 5, then submit again.",
        ),
    ],
)
def test_prove_work_remains(worktree, expected):
    assert prove_work_remains(worktree) == expected
