import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.mark.parametrize("busy,expected", [
    (["/x/lane"], True), ([Path("/x/lane/.claude/worktrees/r1")], True),
    (["/x/other/../lane"], True), (["/x/lane-2", "/x"], False),
    ([], False), (["/elsewhere", "/x/lane/sub"], True),
])
def test_build_running_in_normalizes_and_respects_boundaries(busy, expected):
    from codeteam2.build_running_in import build_running_in
    assert build_running_in(Path("/x/lane"), iter(busy)) is expected
