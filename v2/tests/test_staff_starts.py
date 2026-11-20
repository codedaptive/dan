"""staff_starts (work order staff-agent-resume): the absent staff sessions plan starts, in session order: those not
already starting that have pending mail waiting (plan passes only real mail) or a wake asked for (the missing-agent
check's resume asks for one). Lanes are never among them. Unit tests: plain dicts in, a list of keys out."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.staff_starts import staff_starts  # noqa: E402

MAIL = [(7, 1_000.0)]


class StaffStartsTests(unittest.TestCase):
    def test_absent_staff_with_mail_starts(self):
        self.assertEqual(staff_starts([("orc", "staff")], {"orc": "absent"}, {"orc": MAIL}, {}, set()), ["orc"])

    def test_absent_staff_with_a_wake_asked_for_starts_without_mail(self):
        st = {"designer": {"wake_requested": 1_500.0}}
        self.assertEqual(staff_starts([("designer", "staff")], {"designer": "absent"}, {}, st, set()),
                         ["designer"])

    def test_absent_staff_with_neither_mail_nor_a_wake_stays_down(self):
        for why, rec, pending in (("no record", None, {}), ("no wake field", {"sid": "s1"}, {}),
                                  ("wake cleared", {"wake_requested": None}, {}),
                                  ("wake zero", {"wake_requested": 0}, {}),
                                  ("empty mail", {"wake_requested": None}, {"designer": []})):
            with self.subTest(why=why):
                st = {} if rec is None else {"designer": rec}
                self.assertEqual(staff_starts([("designer", "staff")], {"designer": "absent"}, pending, st, set()),
                                 [])

    def test_staff_already_starting_is_not_started_again(self):
        st = {"designer": {"wake_requested": 1_500.0}}
        self.assertEqual(staff_starts([("designer", "staff")], {"designer": "absent"}, {"designer": MAIL}, st,
                                      {"designer"}), [])

    def test_staff_that_is_running_is_not_started(self):
        st = {"designer": {"wake_requested": 1_500.0}}
        for status in ("idle", "done", "working", "blocked", "unknown"):
            with self.subTest(status=status):
                self.assertEqual(staff_starts([("designer", "staff")], {"designer": status}, {"designer": MAIL},
                                              st, set()), [])

    def test_lanes_are_never_started_here(self):
        st = {"a": {"wake_requested": 1_500.0}, "b": {}}
        self.assertEqual(staff_starts([("a", "lane"), ("b", "lane")], {"a": "absent", "b": "absent"},
                                      {"b": MAIL}, st, set()), [])

    def test_keys_come_in_session_order(self):
        sessions = [("kong", "staff"), ("a", "lane"), ("orc", "staff"), ("designer", "staff"), ("nagatha", "staff")]
        status = {"kong": "absent", "a": "absent", "orc": "absent", "designer": "idle", "nagatha": "absent"}
        pending = {"orc": MAIL, "a": MAIL}
        st = {"kong": {"wake_requested": 1_500.0}, "nagatha": {"wake_requested": None}}
        self.assertEqual(staff_starts(sessions, status, pending, st, set()), ["kong", "orc"])


if __name__ == "__main__":
    unittest.main()
