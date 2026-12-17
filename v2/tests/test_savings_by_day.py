# codechi:test rit
from datetime import datetime, timedelta, timezone

import pytest

from dan.deck.collect.savings_by_day import savings_by_day


UTC = timezone.utc
NOW = datetime(2026, 11, 20, 12, tzinfo=UTC).timestamp()


def record(day, folder, tool, saving, hour=12):
    return {"time": datetime(2026, 11, day, hour, tzinfo=UTC).timestamp(),
            "folder": folder, "tool": tool, "saving": saving}


TEAM_B_FIRST = [{"name": "team-b", "root": "/x/team/.", "manifest": "/a/b.toml"},
                {"name": "team-a", "root": "/x/team", "manifest": "/z/a.toml"}]
LOCAL_DAY_NOW = datetime(2026, 11, 20, 23, 45, tzinfo=UTC).timestamp()


def empty_days(*days):
    return [{"day": f"2026-11-{d}", "teams": []} for d in days]


# Each row ends with tool_order: the second team of the first day, its tools in order; None when not checked.
ROWS = [
    pytest.param([record(20, "/x/b/a", "ccwuji", 300), record(20, "/x/a", "cctao", 5),
                  record(20, "/x/b", "ts", 1200), record(20, "/unknown", "ts", -4),
                  record(20, "/x/b", "ts", 10), record(19, "/x/b", "cctao", 20),
                  record(20, "/ignored/a", "ccwuji", 2)],
                 [{"name": "beta", "root": "/x/b", "manifest": "/m/b.toml"},
                  {"name": "alpha", "root": "/x/a", "manifest": "/m/a.toml"},
                  {"name": "bad", "root": None}, {"name": "missing"}], NOW, UTC, False,
                 [{"day": "2026-11-20", "teams": [
                     {"team": "alpha", "total": 5, "tools": {"cctao": 5}},
                     {"team": "beta", "total": 1510, "tools": {"ts": 1210, "ccwuji": 300}},
                     {"team": "other", "total": -2, "tools": {"ts": -4, "ccwuji": 2}}]},
                  {"day": "2026-11-19", "teams": [{"team": "beta", "total": 20, "tools": {"cctao": 20}}]},
                  *empty_days(18, 17, 16, 15, 14)], ["ts", "ccwuji"], id="team_day_and_tool_totals_with_other_last"),
    # first_only: the row's want is the first day alone.
    pytest.param([record(20, "/x/team/work", "ts", 15)], TEAM_B_FIRST, NOW, UTC, True,
                 {"day": "2026-11-20", "teams": [{"team": "team-a", "total": 15, "tools": {"ts": 15}}]},
                 None, id="equal_roots_choose_the_first_manifest_file_name"),
    pytest.param([record(20, "/x/team/work", "ts", 15)], TEAM_B_FIRST[::-1], NOW, UTC, True,
                 {"day": "2026-11-20", "teams": [{"team": "team-a", "total": 15, "tools": {"ts": 15}}]},
                 None, id="equal_roots_in_the_other_team_order"),
    pytest.param([record(20, "/x", "ts", 1), record(14, "/x", "ts", 2), record(13, "/x", "ts", 100),
                  record(21, "/x", "ts", 200)], [], NOW, UTC, False,
                 [{"day": "2026-11-20", "teams": [{"team": "other", "total": 1, "tools": {"ts": 1}}]},
                  *empty_days(19, 18, 17, 16, 15),
                  {"day": "2026-11-14", "teams": [{"team": "other", "total": 2, "tools": {"ts": 2}}]}],
                 None, id="today_and_six_days_before_but_not_seven_or_future"),
    pytest.param([record(13, "/x", "ts", 3), record(21, "/x", "cctao", 8)], [], NOW, UTC, False, [],
                 None, id="no_records_in_the_window"),
    pytest.param([], [], NOW, UTC, False, [], None, id="no_records"),
    *(pytest.param([record(20, "/x", "ts", 2), {"time": bad_time, "folder": "/x", "tool": "ts", "saving": 100},
                    record(20, "/x", "ts", 3)], [], NOW, tz, True,
                   {"day": "2026-11-20", "teams": [{"team": "other", "total": 5, "tools": {"ts": 5}}]},
                   None, id=f"out_of_range_local_day_skipped_{i}")
      for i, (bad_time, tz) in enumerate(((-62135596800.0, timezone(timedelta(hours=-6))),
                                          (253402299000.0, timezone(timedelta(hours=1)))))),
    pytest.param([{"time": datetime(2026, 11, 20, 23, 30, tzinfo=UTC).timestamp(), "folder": "/x", "tool": "cctao",
                   "saving": 7}], [], LOCAL_DAY_NOW, timezone(timedelta(hours=1)), False,
                 [{"day": "2026-11-21", "teams": [{"team": "other", "total": 7, "tools": {"cctao": 7}}]},
                  *empty_days(20, 19, 18, 17, 16, 15)],
                 None, id="the_local_day_of_the_given_timezone_for_record_and_now"),
]


@pytest.mark.parametrize(("records", "teams", "now", "tz", "first_only", "want", "tool_order"), ROWS)
def test_savings_by_day(records, teams, now, tz, first_only, want, tool_order):
    days = savings_by_day(records, teams, now, tz=tz)
    assert (days[0] if first_only else days) == want
    if tool_order is not None:
        assert list(days[0]["teams"][1]["tools"]) == tool_order
