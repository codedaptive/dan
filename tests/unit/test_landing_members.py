# codechi:test zit
"""A test moved into integration is owed by every zone that owns it."""
from types import SimpleNamespace

import pytest
from dan.landing.queue.members import owe_member_moves


@pytest.mark.parametrize("group,owners,zones", [
    ("integration", ["B"], ["B"]), ("integration", ["B", "C"], ["B", "C"]),
    ("integration", [], ["A"]), ("validation", [], []),
])
def test_move_owed_by_all_tied_owners_or_work_order_zone(group, owners, zones):
    path = f"A/tests/{group}/test_x.py"
    move = {"path": path, "from": "A/tests/unit/test_x.py", "to": path, "group": group}
    entry = {"zones": []}
    owe_member_moves(SimpleNamespace(zones={name: ["A/tests"] for name in owners}), entry, {"zone": "A"}, [move], ports=None)
    assert entry == ({"zones": zones, "integration": "owed", "files": [path]} if group == "integration" else {"zones": []})
