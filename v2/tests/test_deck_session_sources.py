"""Tests for collect/_session_sources.py through collect(): which status-line log gives a session's context and cost."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import NOW, iso, orc_team, orc_team_snapshot, write_jsonl  # noqa: E402


def status_row(sid, ts, used, cost, cwd):
    """A status-line record of session sid with its context use and its cost so far, written from folder cwd."""
    raw = {"session_id": sid, "cwd": str(cwd), "context_window": {"used_percentage": used,
                                                                  "context_window_size": 1000000},
           "cost": {"total_cost_usd": cost}, "model": {"id": "claude-opus"}}
    return {"ts": iso(ts), "session_id": sid, "cwd": str(cwd), "raw": raw}


class SessionMetricsCwdTests(unittest.TestCase):
    """A session's status-line record is also looked for in the log named for the folder its transcript's last
    record names (DECISIONS 197): the orchestrator is launched in alpha-launch and has since moved to elsewhere."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_the_orchestrators_context_cost_and_seat_cost(self):
        """Each row: the logs (name: records of (sid, seconds before NOW or None for no ts, used %, cost, folder)),
        the transcript's last cwd (None: no cwd), whether elsewhere is a worktree holding sub, and the row's
        (used %, session cost) and seat cost (None: not checked). L is the launch folder, E elsewhere."""
        rows = [
            ("a record only in the log of the transcript's cwd",
             {"alpha-launch": [("sid-other", 60, 77, 7.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             "E", False, (19, 19.31), None),
            ("a newer record in the transcript's cwd log wins over an older one in the launch log",
             {"alpha-launch": [("sid-orc", 600, 30, 5.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             "E", False, (19, 19.31), None),
            ("a transcript without a cwd takes the launch log's record",
             {"alpha-launch": [("sid-orc", 600, 30, 5.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             None, False, (30, 5.0), None),
            # No .git anywhere: the cwd is its own root. 19.31 + 2.0 are under elsewhere; 100.0 is under the launch
            # folder and would be the sum if the launch root were used.
            ("a win in the transcript's cwd log counts seat cost under that cwd",
             {"elsewhere": [("sid-orc", 60, 19, 19.31, "E"), ("sid-x", 120, 5, 2.0, "E/sub"),
                            ("sid-y", 120, 5, 100.0, "L")]},
             "E", False, (19, 19.31), 21.31),
            # The cwd is elsewhere/sub inside the worktree elsewhere: the record is in sub.jsonl and seat cost covers
            # elsewhere (19.31 + 2.0), not only elsewhere/sub (19.31), nor the launch folder's 100.0.
            ("a win in the log of a cwd inside a worktree counts seat cost under the worktree's root",
             {"sub": [("sid-orc", 60, 19, 19.31, "E/sub"), ("sid-x", 120, 5, 2.0, "E/other"),
                      ("sid-y", 120, 5, 100.0, "L")]},
             "E/sub", True, (19, 19.31), 21.31),
            # The launch log's record is newer, so it wins; 30.0 + 4.0 are under the launch folder, and 50.0 (under
            # elsewhere) would be counted if the transcript cwd's root were used.
            ("a win in the launch log counts seat cost under the launch folder",
             {"alpha-launch": [("sid-orc", 60, 30, 30.0, "L"), ("sid-p", 120, 5, 4.0, "L/sub"),
                               ("sid-q", 120, 5, 50.0, "E")],
              "elsewhere": [("sid-orc", 600, 19, 19.31, "E")]},
             "E", False, (30, 30.0), 34.0),
            ("a timestamp tie takes the launch log's record",
             {"alpha-launch": [("sid-orc", 60, 30, 5.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             "E", False, (30, 5.0), None),
            ("an undated record in the launch log loses to a dated one in the transcript's cwd log",
             {"alpha-launch": [("sid-orc", None, 30, 5.0, "L")], "elsewhere": [("sid-orc", 600, 19, 19.31, "E")]},
             "E", False, (19, 19.31), None),
        ]
        for i, (name, logs, last_cwd, worktree, cells, seat) in enumerate(rows):
            root = self.root / f"row-{i}"
            root.mkdir()
            dirs, _, launch = orc_team(root, "alpha-launch")
            elsewhere = root / "elsewhere"

            def folder(spec):
                head, _, rest = spec.partition("/")
                base = launch if head == "L" else elsewhere
                return base / rest if rest else base

            if worktree:
                (elsewhere / "sub").mkdir(parents=True)
                (elsewhere / ".git").mkdir()
            for log, records in logs.items():
                rows_out = []
                for sid, age, used, cost, where in records:
                    record = status_row(sid, NOW - (age or 0), used, cost, folder(where))
                    if age is None:
                        del record["ts"]
                    rows_out.append(record)
                write_jsonl(dirs["metrics_dir"] / f"{log}.jsonl", rows_out)
            last = {"type": "assistant", "timestamp": iso(NOW - 100),
                    "message": {"content": [{"type": "text", "text": "ok"}]}}
            first = {"type": "user", "timestamp": iso(NOW - 200), "message": {"content": "[codeteam] hi"}}
            if last_cwd is not None:
                last["cwd"], first["cwd"] = str(folder(last_cwd)), str(launch)
            write_jsonl(dirs["projects_dir"] / "-tessa" / "sid-orc.jsonl", [first, last])
            with self.subTest(name):
                team = orc_team_snapshot(self.c, dirs)["teams"][0]
                orc = next(s for s in team["sessions"] if s["key"] == "orc")
                cost = orc.get("cost") or {}
                self.assertEqual(((orc.get("context") or {}).get("used_pct"), cost.get("session_usd")), cells)
                if seat is not None:
                    self.assertAlmostEqual(cost.get("seat_today_usd"), seat)


if __name__ == "__main__":
    unittest.main()
