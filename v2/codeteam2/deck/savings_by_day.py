"""The savings panel's data: read_savings records summed per day, team and tool over the last seven days."""
import os.path
from datetime import datetime, timedelta

from .read_savings import TOOLS
from .savings_team import savings_team

WINDOW_DAYS = 7


def savings_by_day(records, teams, now, tz=None) -> list[dict]:
    """Seven {"day": ISO date, "teams": [...]} entries, today first (today is now's date in tz; None is the local
    time zone), or [] when no record's day is in the window. Each team entry is {"team", "total", "tools"}, teams
    in name order with "other" last, tools in TOOLS order and only those with a record that day. A record whose
    time has no local date (out of the platform's range) is skipped. A record's team
    is the snapshot team (its "name" and str "root") whose root holds its folder, else "other"; of teams with
    equal roots, the one whose "manifest" file name sorts first."""
    today = datetime.fromtimestamp(now, tz).date()
    days = [(today - timedelta(days=n)).isoformat() for n in range(WINDOW_DAYS)]
    rooted = (t for t in teams if isinstance(t.get("root"), str))
    roots = [(t["name"], t["root"]) for t in sorted(rooted, key=lambda t: os.path.basename(t["manifest"]))]
    sums = {}
    for rec in records:
        day = _local_day(rec["time"], tz)
        if day in days:
            tools = sums.setdefault(day, {}).setdefault(savings_team(rec["folder"], roots), {})
            tools[rec["tool"]] = tools.get(rec["tool"], 0) + rec["saving"]
    if not sums:
        return []
    order = [label for label, _ in TOOLS]
    return [{"day": day, "teams": [
                {"team": team, "total": sum(tools.values()),
                 "tools": {label: tools[label] for label in order if label in tools}}
                for team, tools in sorted(sums.get(day, {}).items(), key=lambda kv: (kv[0] == "other", kv[0]))]}
            for day in days]


def _local_day(at, tz):
    """The ISO date of epoch time at in tz, or None when the platform cannot convert it (out of range)."""
    try:
        return datetime.fromtimestamp(at, tz).date().isoformat()
    except (ValueError, OverflowError, OSError):
        return None
