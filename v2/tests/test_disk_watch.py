"""The loop logs low disk space once per level, re-arms after recovery, and tells nobody."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.scheduler import runtime_disk_watch  # noqa: E402


@pytest.mark.parametrize("free, warned, options, expected, check", [
    pytest.param(120, None, {}, (None, None), "pair", id="plenty"),
    pytest.param(15, 50, {}, 20, "level_text", id="next_level"),
    pytest.param(60, 50, {}, (50, None), "pair", id="between_levels"),
    pytest.param(90, 20, {}, (20, None), "pair", id="recovery_start"),
    pytest.param(90, 20, {"above_s": 7199}, (20, None), "pair", id="before_rearm"),
    pytest.param(90, 20, {"above_s": 7200}, (None, None), "pair", id="rearm"),
    pytest.param(40, None, {}, 50, "level", id="warn_after_rearm"),
])
def test_disk_warning_cases(free, warned, options, expected, check):
    result = patrol.disk_warning(free, warned, **options)
    if check == "pair":
        assert result == expected
    else:
        assert result[0] == expected
        if check == "level_text":
            assert "below 20 GiB" in result[1]


class DiskWatchTest(unittest.TestCase):
    def runtime(self):
        team = SimpleNamespace(t=SimpleNamespace(root=Path("/")))
        return SimpleNamespace(team=team, store=Mock(), herdr=Mock(), log=Mock())

    def test_checked_once_a_minute_and_logged_once(self):
        rt, st = self.runtime(), {}
        with patch.object(runtime_disk_watch, "disk_free_gib", return_value=30.0) as free:
            Runtime.disk_watch(rt, st, 1000.0)
            Runtime.disk_watch(rt, st, 1030.0)
            Runtime.disk_watch(rt, st, 1061.0)
        self.assertEqual(free.call_args_list, [call(Path("/")), call(Path("/"))])
        rt.store.add.assert_not_called()
        rt.herdr.notify.assert_not_called()
        rt.log.assert_called_once()
        self.assertIn("30 GiB", rt.log.call_args.args[0])

    def test_hourly_swing_logs_once_per_level_without_messages(self):
        rt, st = self.runtime(), {}
        frees = [30.0, 90.0, 35.0, 90.0, 18.0, 90.0, 90.0, 90.0, 40.0]
        times = [0, 1800, 3600, 5400, 7200, 9000, 12600, 16200, 18000]
        with patch.object(runtime_disk_watch, "disk_free_gib", side_effect=frees):
            for t in times:
                Runtime.disk_watch(rt, st, 1000.0 + t)
        rt.store.add.assert_not_called()
        rt.herdr.notify.assert_not_called()
        self.assertEqual(rt.log.call_count, 3)
        for logged, token in zip(rt.log.call_args_list, ("30 GiB", "18 GiB", "40 GiB")):
            self.assertIn(token, logged.args[0])

    def test_zero_turns_it_off(self):
        rt, st = self.runtime(), {}
        rt.team.disk_check_s = 0
        with patch.object(runtime_disk_watch, "disk_free_gib", return_value=5.0) as free:
            Runtime.disk_watch(rt, st, 1000.0)
        free.assert_not_called()

    def test_an_unreadable_volume_is_logged_and_skipped(self):
        rt, st = self.runtime(), {}
        with patch.object(runtime_disk_watch, "disk_free_gib", return_value=None) as free:
            Runtime.disk_watch(rt, st, 1000.0)
        free.assert_called_once_with(Path("/"))
        rt.store.add.assert_not_called()
        rt.herdr.notify.assert_not_called()
        rt.log.assert_called_once()
        self.assertIn("skipped", rt.log.call_args.args[0])
        self.assertNotIn("GiB", rt.log.call_args.args[0])
        self.assertNotIn("warned", st["_disk"])


if __name__ == "__main__":
    unittest.main()
