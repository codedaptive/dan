# codechi:test rit
"""The loop logs low disk space once per level and re-arms after recovery."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest
from dan.policy import disk_warning as patrol
from dan.scheduler.runtime import Runtime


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
        team = SimpleNamespace(data=SimpleNamespace(root=Path("/")), product="dan")
        return SimpleNamespace(team=team, ports=SimpleNamespace(disk_free_gib=None), store=Mock(), herdr=Mock(),
                               log=Mock(), creator_sender=Mock())

    def test_checked_once_a_minute_and_logged_once(self):
        rt, st = self.runtime(), {}
        with patch.object(rt.ports, "disk_free_gib", return_value=30.0) as free:
            Runtime.disk_watch(rt, st, 1000.0)
            Runtime.disk_watch(rt, st, 1030.0)
            Runtime.disk_watch(rt, st, 1061.0)
        self.assertEqual(free.call_args_list, [call(Path("/")), call(Path("/"))])
        rt.store.add.assert_not_called()
        warnings = [c.args[0] for c in rt.log.call_args_list if "GiB" in c.args[0]]
        self.assertEqual(len(warnings), 1)
        self.assertIn("30 GiB", warnings[0])

    def test_hourly_swing_logs_once_per_level_and_alarms_once(self):
        rt, st = self.runtime(), {}
        frees = [30.0, 90.0, 35.0, 90.0, 18.0, 90.0, 90.0, 90.0, 40.0]
        times = [0, 1800, 3600, 5400, 7200, 9000, 12600, 16200, 18000]
        with patch.object(rt.ports, "disk_free_gib", side_effect=frees):
            for t in times:
                Runtime.disk_watch(rt, st, 1000.0 + t)
        rt.store.add.assert_not_called()
        self.assertEqual(rt.herdr.notify.call_count, 1)
        warnings = [c.args[0] for c in rt.log.call_args_list if "GiB" in c.args[0]]
        self.assertEqual(len(warnings), 3)
        for logged, token in zip(warnings, ("30 GiB", "18 GiB", "40 GiB")):
            self.assertIn(token, logged)

    def test_zero_turns_it_off(self):
        rt, st = self.runtime(), {}
        rt.team.disk_check_s = 0
        with patch.object(rt.ports, "disk_free_gib", return_value=5.0) as free:
            Runtime.disk_watch(rt, st, 1000.0)
        free.assert_not_called()

    def test_an_unreadable_volume_is_logged_and_skipped(self):
        rt, st = self.runtime(), {}
        with patch.object(rt.ports, "disk_free_gib", return_value=None) as free:
            Runtime.disk_watch(rt, st, 1000.0)
        free.assert_called_once_with(Path("/"))
        rt.store.add.assert_not_called()
        rt.herdr.notify.assert_not_called()
        rt.log.assert_called_once()
        self.assertIn("skipped", rt.log.call_args.args[0])
        self.assertNotIn("GiB", rt.log.call_args.args[0])
        self.assertNotIn("warned", st["_disk"])


def test_disk_read_recovers_on_next_interval(tmp_path):
    from dataclasses import replace

    from loop_support import make_runtime

    team = SimpleNamespace(data=SimpleNamespace(root=tmp_path))
    readings = iter([None, 100.0])
    logs = []
    rt = make_runtime(team, log=logs.append)
    rt.ports = replace(rt.ports, disk_free_gib=lambda path: next(readings))
    state = {}
    rt.disk_watch(state, 1000)
    assert logs == ["disk check skipped: free space unreadable"]
    assert state == {"_disk": {"at": 1000}}
    rt.disk_watch(state, 1060)
    assert state["_disk"]["free_gib"] == 100.0
