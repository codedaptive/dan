"""share/codeteam_carried_orders.py (Orc-Codegraph #4653, D559): which other open work orders a landing set carries
commits of. Unit tests (rule 11): a pure function over commit lists and cut times."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_carried_order import Order
from codeteam_carried_orders import carried_orders

EARLY = datetime.fromisoformat("2026-11-17T09:00:00-06:00")
LATE = datetime.fromisoformat("2026-11-17T10:00:00-06:00")
HOST = Order("host", ["c2", "c1"], EARLY)
COMMENT = Order("comment", ["c3", "c2", "c1"], LATE)    # seed-schemaless-comment: cut on host's tip, then its own c3
OTHER = Order("other", ["c9"], EARLY)


@pytest.mark.parametrize("members,others,expected,ordered", [
    pytest.param([COMMENT], [HOST, OTHER], {"host": "c2"}, False, id="carries-host"),
    pytest.param([HOST], [COMMENT, OTHER], {}, False, id="host-does-not-carry"),
    pytest.param([COMMENT], [Order("host", ["c4", "c2", "c1"], EARLY)], {"host": "c2"}, False, id="moved-host"),
    pytest.param([Order("host", ["c4", "c2", "c1"], EARLY)], [COMMENT], {}, False, id="moved-host-reverse"),
    pytest.param([Order("beta", ["b1", "s1"], EARLY)], [Order("alpha", ["a1", "s1"], EARLY)],
                 {"alpha": "s1"}, False, id="same-second-beta"),
    pytest.param([Order("alpha", ["a1", "s1"], EARLY)], [Order("beta", ["b1", "s1"], EARLY)],
                 {}, False, id="same-second-alpha"),
    pytest.param([Order("m", ["a", "b", "c"], LATE)], [Order("w", ["c", "b"], EARLY)],
                 {"w": "c"}, False, id="first-shared"),
    pytest.param([Order("twin", ["c2", "c1"], LATE)], [HOST], {"host": "c2"}, False, id="twin"),
    pytest.param([HOST], [Order("twin", ["c2", "c1"], LATE)], {"twin": "c2"}, False, id="twin-reverse"),
    pytest.param([Order("m", ["c3"], LATE)], [HOST], {}, False, id="not-shared"),
    pytest.param([Order("m", [], LATE)], [HOST], {}, False, id="empty-member"),
    pytest.param([COMMENT], [Order("host", [], EARLY)], {}, False, id="empty-other"),
    pytest.param([Order("m1", ["b", "x"], LATE), Order("m2", ["a", "y"], LATE)],
                 [Order("zeta", ["b"], EARLY), Order("alpha", ["a"], EARLY)],
                 ["alpha", "zeta"], True, id="several-in-order"),
])
def test_carried_orders(members, others, expected, ordered):
    result = carried_orders(members, others)
    assert (list(result) if ordered else result) == expected
