"""Tests for a team's messages.db summary (collect/_messages.py, read on a new Cache: fresh_messages), its waiting
broadcasts counted apart, and each message's target, read directly and through collect()."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path

import deck_support
from deck_support import (HOUR, MIN, NOW, CollectReaderCase, ReadOnlyHerdr, fresh_messages, iso,
                          orc_team, orc_team_snapshot, silent_lane_fixture)


def epoch(text):
    return dt.datetime.fromisoformat(text).timestamp()


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_message_summary(self):
        """seed_messages' mail: the 29 h old message and the runtime command count nowhere."""
        path, ids, _ = self._mail()
        m = fresh_messages(path, NOW)

        def direct(m):
            text = next(r for r in m["last"] if r["id"] == ids["direct"])["text"]
            return len(text) <= 80, "\n" in text, text.startswith("line one line two")

        rows = [
            # Last hour: direct and broadcast; queued 110 min ago; held 150 min ago.
            ("hourly, oldest first", lambda m: m["hourly"], [0] * 21 + [1, 1, 2]),
            ("last hour", lambda m: m["last_hour"], 2),
            ("queued", lambda m: m["queued"], 1),
            ("held", lambda m: m["held"], 1),
            ("delivered today", lambda m: m["delivered_today"], 2),
            ("broadcasts today", lambda m: m["broadcasts_today"], 1),
            ("top sender", lambda m: list(m["top_senders"][0]), ["Orc", 2]),
            ("yesterday's sender is not a top sender", lambda m: "Old" in [n for n, _ in m["top_senders"]], False),
            ("the last ten, newest first", lambda m: [r["id"] for r in m["last"]],
             [ids[k] for k in ("broadcast", "direct", "queued", "held", "old")]),
            ("text cut to 80 on one line", direct, (True, False, True)),
            ("a: waiting, held, delivered today",
             lambda m: [m["by_target"]["a"][k] for k in ("waiting", "held", "delivered_today")], [1, 0, 0]),
            ("a: oldest waiting", lambda m: epoch(m["by_target"]["a"]["oldest_waiting_ts"]), NOW - 110 * MIN),
            ("b: waiting, held", lambda m: [m["by_target"]["b"][k] for k in ("waiting", "held")], [1, 1]),
            ("b: oldest waiting", lambda m: epoch(m["by_target"]["b"]["oldest_waiting_ts"]), NOW - 150 * MIN),
            ("orc: waiting, delivered today, oldest waiting",
             lambda m: [m["by_target"]["orc"][k] for k in ("waiting", "delivered_today", "oldest_waiting_ts")],
             [0, 2, None]),
        ]
        for name, get, want in rows:
            with self.subTest(name):
                self.assertEqual(get(m), want)

    def test_message_summary_moves_max_id_when_mail_arrives(self):
        path, _, store = self._mail()
        before = fresh_messages(path, NOW)["max_id"]
        store.add("general", "Orc", "REQUEST", "Coord-a", "a", "one more")
        self.assertGreater(fresh_messages(path, NOW)["max_id"], before)

    def test_reading_a_wal_database_with_no_wal_file_leaves_the_folder_as_it_was(self):
        path, _, store = self._mail()
        store.db.close()
        for suffix in ("-wal", "-shm"):
            Path(f"{path}{suffix}").unlink(missing_ok=True)
        before = sorted(os.listdir(path.parent))
        self.assertIsNotNone(fresh_messages(path, NOW))
        self.assertEqual(sorted(os.listdir(path.parent)), before)

    def test_message_summary_of_an_unreadable_or_missing_database_is_none_and_creates_nothing(self):
        for name, content in (("unreadable", b"not a database" * 200), ("missing", None)):
            path = self.root / name / "messages.db"
            path.parent.mkdir()
            if content is not None:
                path.write_bytes(content)
            with self.subTest(name):
                self.assertIsNone(fresh_messages(path, NOW))
                self.assertEqual(path.exists(), content is not None)


class BroadcastCollectTests(unittest.TestCase):
    """Waiting broadcasts (a RULING, or a message to `all` in any case) counted apart from mail (DECISIONS 198), in
    the moot shape made small: a RULING to all fanned out to a, b and c (a's copy held), a NOTE to ALL for b, and
    for the orchestrator a RULING 90 minutes old and two REQUESTs 30 and 20 minutes old. Ride-alongs to orc, a and
    d do not count as waiting, whether alongside real mail or alone; they still count in the window and recent log."""

    def setUp(self):
        from codeteam2.deck import collect
        from codeteam2.store import Store
        self.c = collect
        deck_support.quiet_disk_free(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = {key: {"status": "working", "state_since": NOW - 600, "sid": f"sid-{key}"}
                 for key in ("orc", "a", "d")}
        self.dirs, v2, _ = orc_team(Path(tmp.name), state=state)
        team_file = v2.parent / "team.json"
        team = json.loads(team_file.read_text())
        team["lanes"]["d"] = {"path": "."}
        team_file.write_text(json.dumps(team))
        self.db = v2 / "messages.db"
        store = Store(self.db)

        def put(ts, kind, recipient, target, state="queued", ride=False):
            mid = store.add("general", "Orc-Tessa", kind, recipient, target, "a note", ride=ride)
            store.db.execute("UPDATE messages SET ts=?, state=?, delivered_at=? WHERE id=?",
                             (iso(ts), state, iso(ts) if state == "delivered" else None, mid))
            return mid

        ride_orc = put(NOW - 6 * HOUR, "REQUEST", "Orc-Tessa", "orc", ride=True)
        ride_a = put(NOW - 5 * HOUR, "REQUEST", "Coord-a", "a", ride=True)
        ride_d = put(NOW - 5 * HOUR, "RULING", "all", "d", state="held", ride=True)
        put(NOW - 4 * HOUR, "RULING", "all", "c", state="delivered")
        for target, state in (("a", "held"), ("b", "queued"), ("c", "queued")):
            put(NOW - 3 * HOUR, "RULING", "all", target, state=state)
        put(NOW - 2 * HOUR, "NOTE", "ALL", "b")
        put(NOW - 90 * MIN, "RULING", "Orc-Tessa", "orc")
        put(NOW - 30 * MIN, "REQUEST", "Orc-Tessa", "orc")
        put(NOW - 20 * MIN, "REQUEST", "Orc-Tessa", "orc")
        ride_delivered = put(NOW - 10 * MIN, "NOTE", "all", "d", state="delivered", ride=True)
        self.ride_ids = (ride_orc, ride_a, ride_d, ride_delivered)
        store.db.close()

    def test_message_summary_counts_the_waiting_broadcasts_and_each_targets_oldest_mail(self):
        m = fresh_messages(self.db, NOW)
        orc = m["by_target"]["orc"]
        a = m["by_target"]["a"]
        d = m["by_target"].get("d", {})
        rows = [
            ("queued and held", (m["queued"], m["held"]), (6, 1)),
            ("orc waiting", orc["waiting"], 3),
            ("orc oldest waiting", orc["oldest_waiting_ts"], iso(NOW - 90 * MIN)),
            ("waiting broadcasts", m.get("broadcasts_waiting"), 5),
            ("orc broadcasts", orc.get("broadcasts"), 1),
            ("b broadcasts", m["by_target"]["b"].get("broadcasts"), 2),
            ("orc oldest mail", orc.get("oldest_mail_ts"), iso(NOW - 30 * MIN)),
            ("one real and one ride-along", (a["waiting"], a["held"], a["broadcasts"],
                                             a["oldest_waiting_ts"], a["oldest_mail_ts"]),
             (1, 1, 1, iso(NOW - 3 * HOUR), None)),
            ("only a ride-along waiting", (d.get("waiting", 0), d.get("held", 0), d.get("broadcasts", 0),
                                           d.get("oldest_waiting_ts"), d.get("oldest_mail_ts")),
             (0, 0, 0, None, None)),
            ("window hourly and last hour", (sum(m["hourly"]), m["last_hour"]), (12, 3)),
            ("window senders", m["top_senders"], [["Orc-Tessa", 12]]),
            ("window recipients", m["top_recipients"], [["all", 6], ["Orc-Tessa", 4], ["ALL", 1], ["Coord-a", 1]]),
            ("window broadcasts and deliveries", (m["broadcasts_today"], m["delivered_today"]), (7, 2)),
            ("ride-alongs in recent", all(mid in [r["id"] for r in m["recent"]] for mid in self.ride_ids), True),
            ("delivered ride-along in last", m["last"][0]["id"], self.ride_ids[3]),
            ("ride-along delivery for d", d.get("delivered_today"), 1),
        ]
        for name, got, want in rows:
            with self.subTest(name):
                self.assertEqual(got, want)

    def test_the_team_row_and_the_session_mail_cells_count_the_broadcasts_apart(self):
        """mail_waiting stays the total; a session's mail cell gives its broadcasts and its oldest mail's age."""
        team = orc_team_snapshot(self.c, self.dirs)["teams"][0]
        sessions = {s["key"]: s["mail"] for s in team["sessions"]}
        orc, lane = sessions["orc"], sessions["a"]
        rows = [
            ("the team's mail waiting is the total", team["mail_waiting"], 7),
            ("the team's held", team["messages"]["held"], 1),
            ("the team's broadcasts waiting", team.get("broadcasts_waiting"), 5),
            ("orc: waiting, held, oldest waiting", (orc["waiting"], orc["held"], orc["oldest_waiting_s"]),
             (3, 0, 90 * MIN)),
            ("orc: broadcasts and oldest mail", (orc.get("broadcasts"), orc.get("oldest_mail_s")), (1, 30 * MIN)),
            ("one real and one ride-along: waiting, held", (lane["waiting"], lane["held"]), (1, 1)),
            ("lane: broadcasts and no mail", (lane.get("broadcasts"), lane.get("oldest_mail_s")), (1, None)),
            ("only a ride-along waiting", (sessions["d"]["waiting"], sessions["d"]["held"],
                                           sessions["d"]["broadcasts"], sessions["d"]["oldest_waiting_s"],
                                           sessions["d"]["oldest_mail_s"]), (0, 0, 0, None, None)),
        ]
        for name, got, want in rows:
            with self.subTest(name):
                self.assertEqual(got, want)


class TeamMessageTargetTests(unittest.TestCase):
    def setUp(self):
        from codeteam2.deck import collect
        from codeteam2.store import Store

        self.c = collect
        deck_support.quiet_disk_free(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folders = silent_lane_fixture(root, root / "wt")
        self.path = root / "team-tessa" / "team" / "v2" / "messages.db"
        store = Store(self.path)
        self.addCleanup(store.db.close)
        ids = deck_support.seed_messages(store)
        store.db.execute("UPDATE messages SET recipient=? WHERE id=?", ("all", ids["broadcast"]))
        self.expected = []
        for name in ("broadcast", "direct", "queued", "held", "old"):
            r = store.get(ids[name])
            self.expected.append({"id": r["id"], "ts": r["ts"], "sender": r["sender"], "kind": r["kind"],
                                  "recipient": r["recipient"], "target": r["target"],
                                  "text": " ".join(r["body"][:400].split())[:80]})

    def test_message_summary_last_carries_each_store_target_without_changing_other_fields(self):
        messages = fresh_messages(self.path, NOW)
        self.assertEqual([m["target"] for m in messages["recent"]], ["orc", "orc", "a", "b", "a"])
        self.assertEqual(messages["last"], self.expected)

    def test_collected_team_last_carries_the_target_even_for_a_broadcast(self):
        herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
                              panes=[{"pane_id": "p-a", "label": "tessa-a"}])
        snap = self.c.collect(now=NOW, herdr=herdr, ps_text="", **self.folders)
        last = snap["teams"][0]["messages"]["last"]
        self.assertEqual(self.expected[0]["recipient"], "all")
        self.assertEqual(last, self.expected)
