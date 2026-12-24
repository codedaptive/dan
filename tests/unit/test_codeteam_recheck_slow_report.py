# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.recheck_slow_report import recheck_slow_report


FLAG = {"total_s": 960.0}
ROW = {"wo": "three", "batch": ["one", "two", "three"], "M": "cccccccccccc"}


def setup(records, manifest=None):
    team = SimpleNamespace(notify=Mock(), log=Mock(), m={} if manifest is None else manifest)
    land = SimpleNamespace(landed_rec=Mock(side_effect=lambda team, wo: records.get(wo)),
                           SLOW_TESTS_LIMIT_S=900, report_slow_tests=Mock(),
                           slow_tests_note=Mock(side_effect=lambda head, stage, flag, suffix: suffix),
                           now=Mock(return_value="NOW"))
    return team, land


def test_no_flag_does_nothing():
    team, land = setup({})
    recheck_slow_report(team, land, None, ROW)
    land.landed_rec.assert_not_called()
    land.report_slow_tests.assert_not_called()
    team.notify.assert_not_called()
    team.log.assert_not_called()


@pytest.mark.parametrize("records, source, files, no_notification", [
    ({"one": {"zone": "A", "stage2_tests_s": 1000, "files": ["a", "shared"]},
      "two": {"zone": "B", "stage2_tests_s": 100, "files": ["b"]}, "three": {"zone": "C"}},
     {"wo": "one", "zone": "A", "stage": 5, "commit": "cccccccccccc"}, ["a", "shared"], True),
    ({"one": {"zone": "A", "stage2_tests_s": 1000, "files": ["a", "shared"]},
      "two": {"zone": "B", "stage2_tests_s": 901, "files": ["shared", "b"]}, "three": {"zone": "C", "stage2_tests_s": 100}},
     {"wo": "two", "zone": "B", "stage": 5, "commit": "cccccccccccc"}, ["a", "shared", "b"], False),
], ids=["only-slow", "newest-slow"])
def test_recheck_slow_report_source(records, source, files, no_notification):
    team, land = setup(records)
    recheck_slow_report(team, land, FLAG, ROW)
    land.report_slow_tests.assert_called_once_with(team, FLAG, "one, two, three recheck at M cccccccccc", "Stage 5", source, files)
    if no_notification:
        team.notify.assert_not_called()


LOAD = "load, not a follow-up: no work order it covers had Stage 2 tests over 15 min ({})"
SINGLE = {"wo": "w1", "M": "abcdefghijk"}


@pytest.mark.parametrize("manifest, recipient", [
    ({"seats": {"orchestrator": "Orc-Dan2x"}}, "Orc-Dan2x"),
    ({}, "Orchestrator"),
], ids=["configured-orchestrator", "default-orchestrator"])
@pytest.mark.parametrize("records, row, head, figures", [
    ({"w1": {"stage2_tests_s": 240.0}, "w2": {}}, {"wo": "w2", "batch": ["w1", "w2"], "M": "abcdefghijk"},
     "w1, w2 recheck at M abcdefghij", "w1 Stage 2 4.0 min, w2 Stage 2 not recorded"),
    ({}, SINGLE, None, "w1 Stage 2 not recorded"),
    ({"w1": {"stage2_tests_s": 900.0}}, SINGLE, None, "w1 Stage 2 15.0 min"),
], ids=["none-over-each-figure", "unrecorded-single-work-order", "exactly-900-is-not-over"])
def test_none_over_notifies_load_with_each_stage2_figure(records, row, head, figures, manifest, recipient):
    team, land = setup(records, manifest)
    recheck_slow_report(team, land, FLAG, row)
    text = LOAD.format(figures)
    args = land.slow_tests_note.call_args.args
    assert args[1:] == ("Stage 5", FLAG, text) and head in (None, args[0])
    team.notify.assert_called_once_with(recipient, "NOTE", text)
    land.report_slow_tests.assert_not_called()


def test_load_notification_error_is_logged_and_not_raised():
    team, land = setup({})
    team.notify.side_effect = OSError("disk")
    recheck_slow_report(team, land, FLAG, {"wo": "w1", "M": "abcdefghijk"})
    team.log.assert_called_once_with({"time": "NOW", "slow_tests_error": "OSError: disk"})
