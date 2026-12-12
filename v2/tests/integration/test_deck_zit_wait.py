import json

from conftest import integration_only
from deck_support import CollectReaderCase, lane_agent, silent_lane_snapshot


@integration_only
class ZitWaitTests(CollectReaderCase):
    def test_collect_flags_join_with_zit_lock_open(self):
        wt = self.root / "wt"
        path = self.root / "codeteam-zit-zone%2Fdeck.lock"
        command = "codeteam-land t.toml join wo-b"
        holder = {"pid": 6001, "command": command}
        other = json.dumps({**holder, "since": 123}) + "\n"
        own = json.dumps({"pid": 5001, "command": "codeteam-land t.toml join wo-a", "since": 123}) + "\n"
        stale = json.dumps({"pid": 7001, "command": command, "since": 123}) + "\n"
        waiter_ps = " 5001 13:00 python3 /x/bin/codeteam-land /x/teams/t.toml join wo-a\n"
        holder_ps = f" 6001 13:00 {command}\n"
        waiter_cwd = f"p5001\nfcwd\nn{wt}\n"
        lock = f"f4\nn{path}\n"
        rows = [
            ("join with a zit lock open", "", waiter_ps, waiter_cwd + lock, "zone/deck", None, False),
            ("join with no zit lock open", "", waiter_ps, waiter_cwd, None, None, None),
            ("other live holder", other, waiter_ps + holder_ps, waiter_cwd + lock, "zone/deck", holder, False),
            ("join holds its own lock", own, waiter_ps, waiter_cwd + lock, None, None, False),
            ("unreadable lock record", None, waiter_ps, waiter_cwd + lock, "zone/deck", None, False),
            ("bad JSON", "{bad", waiter_ps, waiter_cwd + lock, "zone/deck", None, False),
            ("stale holder", stale, waiter_ps, waiter_cwd + lock, "zone/deck", None, False),
            ("holder and waiter in worktree", other, waiter_ps + holder_ps,
             waiter_cwd + lock + f"p6001\nfcwd\nn{wt}\n" + lock, "zone/deck", holder, False),
            ("holder found by args without cwd", other, f" 6001 13:00 {command} {wt}\n",
             "p6001\n" + lock, None, None, False),
        ]
        for i, (name, record, ps, lsof, waiting, expected_holder, stalled) in enumerate(rows):
            with self.subTest(name=name):
                if record is None:
                    path.unlink(missing_ok=True)
                    path.mkdir()
                else:
                    if path.is_dir():
                        path.rmdir()
                    path.write_text(record)
                snap = silent_lane_snapshot(
                    self.c, self.root / f"row-{i}", wt, "  PID ELAPSED ARGS\n" + ps, lsof_text=lsof)
                flags = lane_agent(snap)["flags"]
                self.assertEqual(flags["waiting_on_lock"], waiting)
                self.assertEqual(flags.get("lock_holder", "missing"), expected_holder)
                if stalled is not None:
                    self.assertIs(flags["stalled"], stalled)
