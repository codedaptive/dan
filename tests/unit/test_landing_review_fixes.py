# codechi:test zit
"""Stage 3: a work order whose reviewer has seen all its commits and filed findings lands when every open finding is
claimed by the landing set (--fixes) and answered by a commit made after it: its own, or a --with partner's that the
finding's reviewer reviews (D365, Orc-Aimodel #4009: Kong's ncm-conditional#1 fixed in the port after the finding,
#2's test carried in data's work order because tests/ is data's wall). Git and findings are faked; nothing touches a
repo."""
from datetime import datetime
from unittest.mock import patch

import pytest
from dan.landing.review import requests, rereview
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case

PORT = {"wo": "port", "tip": "P" * 40, "fixes": ["f#1", "f#2"]}
DATA = {"wo": "data", "tip": "D" * 40, "fixes": ["f#1", "f#2"]}
PREVIOUS = {"reviewers": {"Kong": "findings"}, "seen": {"Kong": ["P" * 40]}, "tip": "P" * 40}
T1, T2 = "2026-11-12T13:18:50-06:00", "2026-11-12T13:43:34-06:00"


def at(stamp):
    return int(datetime.fromisoformat(stamp).timestamp())


# Each tip's own commits and their committer times: the port's fix of #1 came after #1, its other commit before it;
# data's test commit came after #2.
COMMITS = {"P" * 40: {"p-old": at("2026-11-12T13:00:00-06:00"), "p-fix": at("2026-11-12T13:30:03-06:00")},
           "D" * 40: {"d-test": at("2026-11-12T14:01:51-06:00")}}


def finding(fid, time, by="Kong", wo="port"):
    return {"id": fid, "state": "open", "by": by, "also": [], "wos": [wo], "time": time}


def ranges(files, findings, rec=PORT, members=None, reviewers=("Kong",), commits=COMMITS):
    """reviewer_ranges for the port with nothing unseen; `reviewers` is who stage3_reviewers names."""
    def review_range(team, tip, seen):
        return [] if seen else list(commits.get(tip, {}))

    def times(team, shas, *, ports):
        return {s: t for tip in commits.values() for s, t in tip.items() if s in shas}
    team, ports = review_case(files)
    ports.save_record(team.dir / "findings" / "f.json", findings)
    with patch.object(rereview, "own_commits", side_effect=lambda team, tip, partners, seen, *, ports: review_range(team, tip, seen)), \
            patch.object(rereview, "commit_times", side_effect=times), \
            patch.object(rereview, "stage3_reviewers", return_value=list(reviewers)):
        return rereview.reviewer_ranges(team, rec, PREVIOUS, ["Kong"], members, ports=ports)


def refused(*a, **kw):
    try:
        ranges(*a, **kw)
    except SystemExit as exc:
        assert exc.code == 3
        return True
    return False


def test_reviewer_ranges_finding_fixes(shared_files):
    port, data = dict(PORT, fixes=["f#2"]), dict(DATA, fixes=["f#2"])
    cases = [
        ("own_fix", [finding("f#1", T1)], {}, False),
        ("finding_after_own_commits", [finding("f#1", T1), finding("f#2", T2)], {}, True),
        ("partner_fix", [finding("f#1", T1), finding("f#2", T2)], {"members": [PORT, DATA]}, False),
        ("unclaimed", [finding("f#1", T1), finding("f#2", T2)], {"rec": port, "members": [port, data]}, True),
        ("all_commits_before", [finding("f#1", "2026-11-12T15:00:00-06:00")], {"members": [PORT, DATA]}, True),
        ("partner_not_reviewed", [finding("f#2", T2, by="Perkins")],
         {"members": [PORT, DATA], "reviewers": ("Kong",)}, True),
        ("partner_reviewed", [finding("f#2", T2, by="Perkins")],
         {"members": [PORT, DATA], "reviewers": ("Kong", "Perkins")}, False),
        ("missing_time", [{"id": "f#1", "state": "open", "by": "Kong", "also": [], "wos": ["port"]}],
         {"members": [PORT, DATA]}, True),
    ]
    for row_id, findings, kwargs, is_refused in cases:
        if is_refused:
            assert refused(shared_files, findings, **kwargs), row_id
        else:
            assert ranges(shared_files, findings, **kwargs) == {}, row_id


def test_the_landing_set_reaches_each_members_review_record(shared_files):
    seen = []
    recs = [dict(PORT, zone="Model-NCM"), dict(DATA, zone="data")]

    def record(team, rec, members=None, *, ports):
        seen.append((rec["wo"], [m["wo"] for m in members or []]))
        return {"stage": 3, "wo": rec["wo"], "zone": "z", "feature": rec["wo"], "tip": rec["tip"], "reviewers": {},
                "commits": {}, "seen": {}, "requested": "t", "state": "land"}
    team, ports = review_case(shared_files)
    with patch.object(requests, "stage3_record", side_effect=record):
        requests.queue_stage3(team, recs, {"wo": "port"}, "now", ports=ports)
    assert seen == [("port", ["port", "data"]), ("data", ["port", "data"])], seen


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, requests, 'now')
