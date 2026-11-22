import pytest

from codeteam_owe_test_moves import owe_test_moves

A, B, C = "tests/integration/test_a.py", "tests/integration/test_b.py", "tests/integration/test_c.py"
M, Z = "tests/integration/test_m.py", "tests/integration/test_z.py"


@pytest.mark.parametrize("entry, moves, zones, expected", [
    ({"zones": ["Z3", "Z4"], "other": "kept"}, [(A, "integration")], {A: "Z2"},
     {"integration": "owed", "files": [A], "zones": ["Z2", "Z3", "Z4"], "other": "kept"}),
    ({"integration": "owed", "files": ["a.py"], "zones": ["Z1"]},
     [(B, "integration"), (C, "integration"), (B, "integration")], {B: "Z2", C: "Z2"},
     {"integration": "owed", "files": ["a.py", B, C], "zones": ["Z1", "Z2"]}),
    *[({"integration": "passed", "files": ["old.py"], "zones": ["Z2", "Z1"], "extra": {"x": 1}},
       [("tests/test_a.py", group)], {},
       {"integration": "passed", "files": ["old.py"], "zones": ["Z2", "Z1"], "extra": {"x": 1}})
      for group in ("validation", "unit")],
    ({}, [(Z, "integration"), (A, "integration"), (M, "integration")], {Z: "Z3", A: "Z1", M: "Z2"},
     {"integration": "owed", "files": [Z, A, M], "zones": ["Z1", "Z2", "Z3"]}),
], ids=["adds-owed-file-and-sorted-zone", "owing-entry-no-duplicates", "validation-move-unchanged",
        "unit-move-unchanged", "file-order-kept-zones-sorted"])
def test_owe_test_moves(entry, moves, zones, expected):
    owe_test_moves(entry, [{"path": path, "group": group} for path, group in moves], zones.__getitem__)
    assert entry == expected
