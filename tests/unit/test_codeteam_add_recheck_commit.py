import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
import pytest

from codeteam_add_recheck_commit import add_recheck_commit


@pytest.mark.parametrize("items,finding,changed,expected", [
    pytest.param([{"id": "f#1", "Ms": ["old"]}, {"id": "f#2", "Ms": ["other"]}], "f#2", True,
                 [{"id": "f#1", "Ms": ["old"]}, {"id": "f#2", "Ms": ["other", "new"]}], id="append"),
    pytest.param([{"id": "f#1", "Ms": ["old", "new"]}], "f#1", False,
                 [{"id": "f#1", "Ms": ["old", "new"]}], id="already-present"),
])
def test_add_recheck_commit(items, finding, changed, expected):
    assert add_recheck_commit(items, finding, "new") is changed
    assert items == expected


def test_an_unknown_id_raises():
    with pytest.raises(StopIteration):
        add_recheck_commit([{"id": "f#1", "Ms": []}], "f#9", "new")
