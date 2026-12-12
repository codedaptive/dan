from deck_support import CollectReaderCase, lane_agent, silent_lane_snapshot


class ZitWaitTests(CollectReaderCase):
    def test_collect_reports_join_lock_wait(self):
        wt = self.root / "wt"
        rows = [
            ("join with lock", "f4\nn/r/.git/codeteam-zit-zone%2Fdeck.lock\n", "zone/deck", False),
            ("join without lock", "", None, None),
        ]
        for i, (name, lock, waiting, stalled) in enumerate(rows):
            with self.subTest(name=name):
                snap = silent_lane_snapshot(
                    self.c, self.root / f"row-{i}", wt,
                    "  PID ELAPSED ARGS\n 5001 13:00 python3 /x/bin/codeteam-land /x/teams/t.toml join wo-a\n",
                    lsof_text=f"p5001\nfcwd\nn{wt}\n{lock}")
                flags = lane_agent(snap)["flags"]
                self.assertEqual(flags["waiting_on_lock"], waiting)
                if stalled is not None:
                    self.assertIs(flags["stalled"], stalled)
