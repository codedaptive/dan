"""staff_starts (work order staff-agent-resume): the absent staff sessions plan starts, in session order: those not
already starting that have pending mail waiting (plan passes only real mail) or a wake asked for (the missing-agent
check's resume asks for one). Lanes are never among them. Unit tests: plain dicts in, a list of keys out."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.staff_starts import staff_starts  # noqa: E402

MAIL = [(7, 1_000.0)]


@pytest.mark.parametrize("sessions, status, pending, st, starting, expected", [
    pytest.param([("orc", "staff")], {"orc": "absent"}, {"orc": MAIL}, {}, set(), ["orc"], id="mail"),
    pytest.param([("designer", "staff")], {"designer": "absent"}, {},
                 {"designer": {"wake_requested": 1_500.0}}, set(), ["designer"], id="wake"),
    *[pytest.param([("designer", "staff")], {"designer": "absent"}, pending,
                   {} if rec is None else {"designer": rec}, set(), [], id=why)
      for why, rec, pending in (("no-record", None, {}), ("no-wake-field", {"sid": "s1"}, {}),
                                ("wake-cleared", {"wake_requested": None}, {}),
                                ("wake-zero", {"wake_requested": 0}, {}),
                                ("empty-mail", {"wake_requested": None}, {"designer": []}))],
    pytest.param([("designer", "staff")], {"designer": "absent"}, {"designer": MAIL},
                 {"designer": {"wake_requested": 1_500.0}}, {"designer"}, [], id="already-starting"),
    *[pytest.param([("designer", "staff")], {"designer": status}, {"designer": MAIL},
                   {"designer": {"wake_requested": 1_500.0}}, set(), [], id=f"running-{status}")
      for status in ("idle", "done", "working", "blocked", "unknown")],
    pytest.param([("a", "lane"), ("b", "lane")], {"a": "absent", "b": "absent"}, {"b": MAIL},
                 {"a": {"wake_requested": 1_500.0}, "b": {}}, set(), [], id="lanes"),
    pytest.param([("kong", "staff"), ("a", "lane"), ("orc", "staff"), ("designer", "staff"), ("nagatha", "staff")],
                 {"kong": "absent", "a": "absent", "orc": "absent", "designer": "idle", "nagatha": "absent"},
                 {"orc": MAIL, "a": MAIL}, {"kong": {"wake_requested": 1_500.0},
                                             "nagatha": {"wake_requested": None}},
                 set(), ["kong", "orc"], id="session-order"),
])
def test_staff_starts(sessions, status, pending, st, starting, expected):
    assert staff_starts(sessions, status, pending, st, starting) == expected
