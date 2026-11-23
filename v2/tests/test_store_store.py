"""codeteam v2 unit tests: the message store."""
import tempfile
import unittest
from pathlib import Path

from codeteam2.store import RUNTIME, Store  # noqa: E402
from codeteam2.store.real_mail import real_mail


class StoreTests(unittest.TestCase):
    def test_real_mail(self):
        cases = [
            ("empty", [], []),
            ("all real", [{"id": 1, "ride": 0}, {"id": 2, "ride": False}],
             [{"id": 1, "ride": 0}, {"id": 2, "ride": False}]),
            ("all ride", [{"id": 1, "ride": 1}, {"id": 2, "ride": 1}], []),
            ("mixed", [{"id": 1, "ride": 0}, {"id": 2, "ride": 1},
                       {"id": 3, "ride": None}, {"id": 4, "ride": 1}],
             [{"id": 1, "ride": 0}, {"id": 3, "ride": None}]),
        ]
        for name, rows, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(real_mail(rows), expected)

    def test_recent_matches_unicode_sender_case(self):
        cases = [  # (stored sender, stored target, query target, expected ids)
            ("coord-équipe", "other", "Coord-Équipe", [1]),
            ("Orc", "coord-équipe", "Coord-Équipe", []),
        ]
        for sender, stored, target, expected in cases:
            with self.subTest(sender=sender, stored=stored, target=target):
                with tempfile.TemporaryDirectory() as d:
                    store = Store(Path(d) / "m.db")
                    store.add("general", sender, "NOTE", stored, stored, "message")
                    self.assertEqual([row["id"] for row in store.recent(target=target, limit=20)], expected)

    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(Path(d) / "m.db")
            a = s.add("general", "Orc", "request", "Coord-a", "a", "do x")
            b = s.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "/compact")
            self.assertEqual([m["id"] for m in s.pending("a")], [a, b])
            s.mark(a, "delivered")
            self.assertEqual([m["id"] for m in s.pending("a")], [b])
            s.mark(b, "held", "agent_blocked")
            self.assertEqual([m["id"] for m in s.pending("a")], [])          # held: not the loop's to deliver
            self.assertEqual([m["id"] for m in s.pending("a", held=True)], [b])
            self.assertEqual(s.get(a)["kind"], "REQUEST")
            self.assertEqual(s.counts()["a"], {"delivered": 1, "held": 1})
            self.assertEqual([m["id"] for m in s.after(0)], [a])     # runtime commands are not team messages
            log = (Path(d) / "messages.log").read_text()
            self.assertIn("do x", log)
            self.assertNotIn("/compact", log)

    def test_drop_reports_per_id(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(Path(d) / "m.db")
            q, h, aw, dl, gone = (s.add("general", "Orc", "NOTE", "Coord-a", "a", f"m{i}") for i in range(5))
            s.mark(h, "held", "agent_blocked")
            s.mark(aw, "delivered")             # delivered, its turn not yet seen: still droppable
            s.mark(dl, "delivered")             # delivered and taken: it is the session's now
            s.drop([gone], "earlier")
            got = s.drop([q, h, aw, dl, gone, 9999], "by hand", awaiting={aw})
            self.assertEqual({k: got[k] for k in (q, h, aw)}, {q: "dropped", h: "dropped", aw: "dropped"})
            for mid in (dl, gone, 9999):
                self.assertIsInstance(got[mid], str)
                self.assertTrue(got[mid])
                self.assertNotEqual(got[mid], "dropped", mid)
            self.assertEqual(s.get(dl)["state"], "delivered")
            self.assertEqual(s.get(gone)["note"], "earlier")    # an already dropped row is left as it was
            self.assertEqual({s.get(x)["state"] for x in (q, h, aw, gone)}, {"dropped"})

    def test_mark_only_from_leaves_a_changed_row(self):
        """A write conditioned on the state the caller read does not overwrite a drop made since."""
        with tempfile.TemporaryDirectory() as d:
            s = Store(Path(d) / "m.db")
            mid = s.add("general", "Orc", "NOTE", "Coord-a", "a", "x")
            s.mark(mid, "delivered")
            s.mark(mid, "dropped")
            s.mark(mid, "queued", only_from="delivered")
            self.assertEqual(s.get(mid)["state"], "dropped")

    def test_settle_held_delivers_only_the_targets_held_rows(self):
        """settle_held moves the target's held rows among the ids to delivered (delivered_at set, attempts as they
        were) and returns their ids in ascending order; a queued row, another target's held row and an unknown id are left."""
        with tempfile.TemporaryDirectory() as d:
            s = Store(Path(d) / "m.db")
            h1, h2, queued = (s.add("general", "Orc", "NOTE", "Coord-a", "a", f"m{i}") for i in range(3))
            other = s.add("general", "Orc", "NOTE", "Coord-b", "b", "theirs")
            for mid in (h1, h2, other):
                s.mark(mid, "held", "no turn after 3 prompts")
            before = {mid: dict(s.get(mid)) for mid in (h1, h2, queued, other)}
            self.assertEqual(s.settle_held("a", [h2, queued, other, 9999, h1], "settled: its prompt ran"), [h1, h2])
            for mid in (h1, h2):
                row = s.get(mid)
                self.assertEqual(row["state"], "delivered")
                self.assertIsNotNone(row["delivered_at"])
                self.assertEqual(row["attempts"], before[mid]["attempts"])
            self.assertEqual(dict(s.get(queued)), before[queued])
            self.assertEqual(dict(s.get(other)), before[other])
            self.assertIsNone(s.get(9999))
