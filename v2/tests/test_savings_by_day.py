import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.savings_by_day import savings_by_day


UTC = timezone.utc
NOW = datetime(2026, 11, 20, 12, tzinfo=UTC).timestamp()


def record(day, folder, tool, saving, hour=12):
    return {"time": datetime(2026, 11, day, hour, tzinfo=UTC).timestamp(),
            "folder": folder, "tool": tool, "saving": saving}


def test_team_day_and_tool_totals_with_other_last():
    records = [record(20, "/x/b/a", "mr", 300), record(20, "/x/a", "tm", 5),
               record(20, "/x/b", "ts", 1200), record(20, "/unknown", "ts", -4),
               record(20, "/x/b", "ts", 10), record(19, "/x/b", "tm", 20),
               record(20, "/ignored/a", "mr", 2)]
    teams = [{"name": "beta", "root": "/x/b", "manifest": "/m/b.toml"},
             {"name": "alpha", "root": "/x/a", "manifest": "/m/a.toml"},
             {"name": "bad", "root": None}, {"name": "missing"}]
    assert savings_by_day(records, teams, NOW, tz=UTC) == [
        {"day": "2026-11-20", "teams": [
            {"team": "alpha", "total": 5, "tools": {"tm": 5}},
            {"team": "beta", "total": 1510, "tools": {"ts": 1210, "mr": 300}},
            {"team": "other", "total": -2, "tools": {"ts": -4, "mr": 2}}]},
        {"day": "2026-11-19", "teams": [{"team": "beta", "total": 20, "tools": {"tm": 20}}]},
        {"day": "2026-11-18", "teams": []},
        {"day": "2026-11-17", "teams": []},
        {"day": "2026-11-16", "teams": []},
        {"day": "2026-11-15", "teams": []},
        {"day": "2026-11-14", "teams": []},
    ]
    assert list(savings_by_day(records, teams, NOW, tz=UTC)[0]["teams"][1]["tools"]) == ["ts", "mr"]


@pytest.mark.parametrize("reverse", [False, True])
def test_equal_roots_choose_first_manifest_filename_in_either_team_order(reverse):
    teams = [{"name": "team-b", "root": "/x/team/.", "manifest": "/a/b.toml"},
             {"name": "team-a", "root": "/x/team", "manifest": "/z/a.toml"}]
    if reverse:
        teams.reverse()
    days = savings_by_day([record(20, "/x/team/work", "ts", 15)], teams, NOW, tz=UTC)
    assert days[0] == {"day": "2026-11-20",
                       "teams": [{"team": "team-a", "total": 15, "tools": {"ts": 15}}]}


def test_window_includes_today_and_six_days_before_but_not_seven_or_future():
    records = [record(20, "/x", "ts", 1), record(14, "/x", "ts", 2),
               record(13, "/x", "ts", 100), record(21, "/x", "ts", 200)]
    assert savings_by_day(records, [], NOW, tz=UTC) == [
        {"day": "2026-11-20", "teams": [{"team": "other", "total": 1, "tools": {"ts": 1}}]},
        {"day": "2026-11-19", "teams": []},
        {"day": "2026-11-18", "teams": []},
        {"day": "2026-11-17", "teams": []},
        {"day": "2026-11-16", "teams": []},
        {"day": "2026-11-15", "teams": []},
        {"day": "2026-11-14", "teams": [{"team": "other", "total": 2, "tools": {"ts": 2}}]},
    ]


def test_no_records_in_window_returns_empty_list():
    assert savings_by_day([record(13, "/x", "ts", 3), record(21, "/x", "tm", 8)], [], NOW, tz=UTC) == []
    assert savings_by_day([], [], NOW, tz=UTC) == []


@pytest.mark.parametrize("bad_time,tz", [
    (-62135596800.0, timezone(timedelta(hours=-6))),
    (253402299000.0, timezone(timedelta(hours=1))),
])
def test_out_of_range_local_day_is_skipped_without_losing_good_records(bad_time, tz):
    records = [record(20, "/x", "ts", 2),
               {"time": bad_time, "folder": "/x", "tool": "ts", "saving": 100},
               record(20, "/x", "ts", 3)]
    days = savings_by_day(records, [], NOW, tz=tz)
    assert days[0] == {"day": "2026-11-20",
                       "teams": [{"team": "other", "total": 5, "tools": {"ts": 5}}]}


def test_local_day_boundary_uses_given_timezone_for_record_and_now():
    tz = timezone(timedelta(hours=1))
    now = datetime(2026, 11, 20, 23, 45, tzinfo=UTC).timestamp()
    records = [{"time": datetime(2026, 11, 20, 23, 30, tzinfo=UTC).timestamp(),
                "folder": "/x", "tool": "tm", "saving": 7}]
    assert savings_by_day(records, [], now, tz=tz) == [
        {"day": "2026-11-21", "teams": [{"team": "other", "total": 7, "tools": {"tm": 7}}]},
        {"day": "2026-11-20", "teams": []},
        {"day": "2026-11-19", "teams": []},
        {"day": "2026-11-18", "teams": []},
        {"day": "2026-11-17", "teams": []},
        {"day": "2026-11-16", "teams": []},
        {"day": "2026-11-15", "teams": []},
    ]
