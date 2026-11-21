import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_batch_culprits import batch_culprits


@pytest.mark.parametrize("frames,changes,expected", [
    pytest.param([["a.py", 9], ["a.py", 10], ["a.py", 12], ["a.py", 13]],
                 {"entry": {"a.py": [(10, 12)]}}, {"entry": [["a.py", 10], ["a.py", 12]]}, id="inclusive"),
    pytest.param([["a.py", None], ["b.py", None]], {"one": {"a.py": [(2, 3)]}},
                 {"one": [["a.py", None]]}, id="unknown-line"),
    pytest.param([["shared.py", 99]], {"a": {"shared.py": [(1, 2)]}, "b": {"shared.py": [(4, 5)]}},
                 {"a": [["shared.py", 99]], "b": [["shared.py", 99]]}, id="shared-file"),
    pytest.param([["removed.py", 100]], {"one": {"removed.py": []}},
                 {"one": [["removed.py", 100]]}, id="empty-ranges"),
    pytest.param([["b.py", 4], ["a.py", 1], ["b.py", 2]],
                 {"second": {"a.py": [(1, 1)], "b.py": [(2, 4)]}, "first": {"c.py": [(1, 1)]}},
                 {"second": [["b.py", 4], ["a.py", 1], ["b.py", 2]]}, id="input-order"),
])
def test_batch_culprits(frames, changes, expected):
    assert batch_culprits(frames, changes) == expected
