#!/usr/bin/env python3
"""reported_repeat picks the follow-up whose landed report already covers a new slow-tests flag (R-26, D499; Orc-Moot
#4409: AriaMcpKit's slow#5, #6 and #7 were one cause). A unit test: plain lists and ISO times."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_slow_repeat import REPEAT_HOURS, reported_repeat  # noqa: E402

STEP = "tests AriaMcpKit (packages/kits/AriaMcpKit)"


def item(ident, closed, *, zone="AriaMcpKit", step=STEP, state="closed", closed_by="amk-report"):
    return {"id": ident, "zone": zone, "steps": [{"step": step, "run_s": 262.0}], "state": state,
            "closed": closed, "closed_by": closed_by}


class ReportedRepeatTests(unittest.TestCase):
    def test_reported_repeat(self):
        self.assertEqual(REPEAT_HOURS, 24)
        when = "2026-11-15T02:00:00-06:00"
        rows = [
            ("within-window", [item("slow#5", "2026-11-15T01:07:00-06:00")], when, 0),
            ("at-24-hours", [item("slow#5", "2026-11-14T02:00:00-06:00")], when, 0),
            ("over-24-hours", [item("slow#5", "2026-11-14T02:00:00-06:00")], "2026-11-15T02:00:01-06:00", None),
            ("newest", [item("slow#6", "2026-11-15T02:12:00-06:00"), item("slow#5", "2026-11-15T01:07:00-06:00")],
             "2026-11-15T02:28:00-06:00", 0),
            ("other-zone", [item("slow#2", "2026-11-15T01:00:00-06:00", zone="GeniusLocusKit")], when, None),
            ("other-step", [item("slow#3", "2026-11-15T01:00:00-06:00", step="tests Mootx01-App (apps/Mootx01-App)")], when, None),
            ("dropped", [item("slow#4", "2026-11-15T01:00:00-06:00", state="dropped", closed_by=None)], when, None),
            ("open", [item("slow#5", None, state="open", closed_by=None)], when, None),
            ("later", [item("slow#5", "2026-11-15T03:00:00-06:00")], when, None),
            ("invalid-flag-time", [item("slow#5", "2026-11-15T03:00:00-06:00")], "NOW", None),
            ("invalid-close-time", [item("slow#5", "soon")], when, None),
            ("naive-close-time", [item("slow#5", "2026-11-15T01:00:00")], when, None),
        ]
        for case, items, flag_time, expected in rows:
            with self.subTest(case=case):
                result = reported_repeat(items, "AriaMcpKit", STEP, flag_time)
                self.assertIs(result, items[expected] if expected is not None else None)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    sys.exit(0 if result.wasSuccessful() else 1)
