# codechi:test zit
"""Only the last merge of a landing set contains every member, even for older records."""
import json
from unittest.mock import Mock, patch

import pytest
from dan.landing.review import bookkeeping, records
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import landing_set_log, review_case


@pytest.mark.parametrize("named", [True, False], ids=["set-in-log", "before-d368"])
def test_a_sets_commits_before_its_last_are_inner(shared_files, named):
    team, ports = review_case(shared_files)
    members = ["corpus", "glk", "mootx01"]
    shared_files.write_text(team.dir / "landed.log", landing_set_log(members, named=named))
    if not named:
        for wo in members + ["before"]:
            ports.save_record(team.dir / "wo" / f"{wo}.landed.json",
                              {"wo": wo, "set": members if wo in members else ["before"]})
    assert records.set_inner_commits(team, ports=ports) == {"d5e", "e20"}


@pytest.mark.parametrize("members", [["w1", "w2"], ["w"]], ids=["set", "lone"])
def test_landed_rows_name_only_sets(shared_files, members):
    team, ports = review_case(shared_files)
    tips = [(wo, wo.upper()) for wo in members]
    commits = [(wo, f"M{i}") for i, wo in enumerate(members, 1)]
    ports.git = Mock()
    ports.entry_members = Mock(return_value=tips)
    ports.keep_stage2_records = lambda folder, wo, records: records
    team.log = lambda row: shared_files.append(team.dir / "landed.log", json.dumps(row) + "\n")
    recs = {wo: {"wo": wo, "zone": "A", "tip": tip, "base": "B", "tree": str(team.root / wo),
                 "branch": f"wo/A/{wo}"} for wo, tip in tips}
    for rec in recs.values():
        team.save_wo(rec)
    entry = {"wo": members[0], "base": "B", "zones": ["A"],
             **({"tips": tips} if len(tips) > 1 else {"tip": tips[0][1]})}
    with patch.object(bookkeeping, "cleanup_landing"):
        rows = bookkeeping.record_landing_members(team, entry, "OLD", recs, commits, False, ports=ports)
    if len(members) > 1:
        assert [row["set"] for row in rows] == [["w1", "w2"], ["w1", "w2"]]
        assert records.set_inner_commits(team, ports=ports) == {"M1"}
    else:
        assert "set" not in rows[0]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, bookkeeping, 'git', 'now')


@pytest.mark.parametrize("moved", [False, True])
def test_landed_ref_keeps_the_queued_tip_when_cleanup_observes_new_work(shared_files, moved):
    team, ports = review_case(shared_files)
    ports.git = Mock()
    ports.keep_stage2_records = lambda folder, wo, records: records
    ports.lane_branch_head = Mock()
    rec = dict(wo="w", zone="A", tip="queued", branch="wo/A/w", tree="/tree")
    team.save_wo(rec)
    entry = dict(wo="w", tip="queued", base="base", zones=["A"])

    def observe(t, member, tip, **hooks):
        assert tip == "queued" and t is team
        if moved:
            member["kept_branch"] = {"tip": tip, "head": "later"}

    ports.lane_cleanup_landing = observe
    bookkeeping.record_landing_members(team, entry, "old", {"w": rec}, [("w", "merge")], False, ports=ports)
    ports.git.assert_called_once_with(team.repo, "update-ref", "refs/landed/w", "queued")
    row = json.loads(shared_files.read_text(team.dir / "wo/w.landed.json"))
    assert row["landed_commit"] == "merge"
    assert row.get("kept_branch") == ({"tip": "queued", "head": "later"} if moved else None)
