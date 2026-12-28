# codechi:test zit
"""Approval records, publication recovery and zone moves over an in-memory team."""

import json

import pytest
from dan.landing.approval import returns, storage, verify
from dan.landing.folders.membership import zone_set
from dan.landing.folders.sets import end_set
from dan.landing.land_files import (
    LANDING_FILE,
    MOVES_FILE,
    PUBLISHED_MARK,
    SETS_FILE,
)
from dan.landing.landing.assemble import split_landed
from dan.landing.landing.unapproved import unapproved_members
from dan.landing.moves import publish, records
from dan.landing.moves.locks import file_lock, landing_hold_lock
from dan.landing.publication import journal
from dan.landing.publication.followups import squash_wos
from dan.landing.shared.commands import CommandResult
from dan.paths.landing import PUBLISHED_FILE
from dan.model.process import Result


@pytest.mark.parametrize(
    "text,expected",
    [
        (None, {}),
        ("[]", {}),
        ("bad", {}),
        ("null", {}),
        ("3", {}),
        ('{"a":"later","b":"failed"}', {"a": "later", "b": "failed"}),
    ],
)
def test_moves_record(landing_case, text, expected):
    ports, team = landing_case
    path = team.dir / MOVES_FILE
    if text is not None:
        ports.files.write_text(path, text)
    assert records.moves_record(ports, path) == expected


def test_unreadable_moves_record(landing_case, monkeypatch):
    ports, team = landing_case
    path = team.dir / MOVES_FILE
    ports.files.write_text(path, "{}")

    def denied(path):
        raise PermissionError(path)

    monkeypatch.setattr(ports.files, "read_text", denied)
    assert records.moves_record(ports, path) == {}


def test_concurrent_publish_mark_survives_retry(landing_case):
    ports, team = landing_case
    path = team.dir / MOVES_FILE
    earlier = {"app": "later", "gone": "later"}
    concurrent = {"app": PUBLISHED_MARK + "failed", "web": "conflicted"}
    team.save_record(path, concurrent)
    records.save_moves_record(ports, path, {"app": "later", "gone": "later"}, earlier)
    assert json.loads(ports.files.read_text(path)) == concurrent
    records.save_moves_record(ports, path, {}, concurrent)
    assert not ports.files.exists(path)


@pytest.mark.parametrize("raises", [True, False])
def test_landing_hold_releases_on_exit(landing_case, raises):
    ports, team = landing_case
    path = team.dir / "v55-hold-app.lock"
    try:
        with landing_hold_lock(ports, team, "app"):
            with pytest.raises(BlockingIOError), file_lock(ports, path, wait=False):
                pytest.fail("acquired a held lock")
            if raises:
                raise ValueError("interrupted")
    except ValueError as error:
        assert raises and str(error) == "interrupted"
    with file_lock(ports, path, wait=False):
        assert ports.files.exists(path)


@pytest.mark.parametrize(
    "exit_code,failed,expected", [(None, False, None), (None, True, 1), (3, True, 3), (3, False, 3), (0, True, 1)]
)
def test_moves_after_lock(landing_case, monkeypatch, exit_code, failed, expected):
    ports, team = landing_case
    moved = []

    def move(p, t, zone, change, step):
        moved.append(zone)
        if failed and zone == "app":
            raise SystemExit(1)

    monkeypatch.setattr(publish, "move_published_zones", move)
    outcome = None
    try:
        with publish.moves_after_lock(ports, team):
            team.zone_moves_after_lock.extend([("app", "A", "land"), ("web", "B", "land")])
            assert not moved
            if exit_code is not None:
                raise SystemExit(exit_code)
    except SystemExit as error:
        outcome = error.code
    assert outcome == expected and moved == ["app", "web"]
    assert not hasattr(team, "zone_moves_after_lock")


def test_waiting_and_withdrawal(landing_case):
    ports, team = landing_case
    assert storage.waiting_landing(ports, team) == []
    member = {"change_id": "A", "commit": "tip", "zone": "app"}
    team.save_record(team.dir / LANDING_FILE, member)
    assert storage.waiting_landing(ports, team) == ["A"]
    team.save_record(team.dir / LANDING_FILE, {"batch": [member, {"change_id": "B"}]})
    assert storage.waiting_landing(ports, team) == ["A", "B"]
    target = storage.save_withdrawal(ports, team, member)
    assert target == team.dir / "withdrawn/A.json" and json.loads(ports.files.read_text(target)) == member


def test_approval_follows_waiting_commit(landing_case):
    ports, team = landing_case
    storage.save_approval(ports, team, "app", "A", "review", None)
    team.save_record(team.dir / LANDING_FILE, {"batch": [{"commit": "A"}]})
    storage.save_approval(ports, team, "app", "B", "re-record", "A")
    folder = team.dir / "approvals"
    assert json.loads(ports.files.read_text(folder / "B.json"))["landed"] == "A"
    storage.mark_approval_published(ports, team, "app", "A")
    assert all(json.loads(ports.files.read_text(folder / f"{commit}.json"))["published"] for commit in ("A", "B"))


def test_landing_set_keeps_partner_order(landing_case):
    ports, team = landing_case
    path = team.dir / SETS_FILE
    members = [{"zone": z, "wo": z.upper()} for z in ["web", "app", "core"]]
    team.save_record(path, {"one": {"members": members}, "two": {"members": []}})
    assert zone_set(ports, team, "app") == {"name": "one", "members": members, "partners": ["web", "core"]}
    end_set(ports, team, "one")
    assert json.loads(ports.files.read_text(path)) == {"two": {"members": []}}


def test_split_landed_copies_members_without_proof(landing_case):
    member = {"change_id": "A", "commit": "tip", "zone": "app"}
    proof = {"base": "old", "result_ids": ["id"]}
    for rec in (member | proof, {"batch": [member]} | proof):
        members, shared = split_landed(rec)
        assert members == [member] and shared == proof
        members[0]["zone"] = "new"
        assert rec.get("batch", [rec])[0]["zone"] == "app"


def test_resumed_publication_is_idempotent(landing_case):
    ports, team = landing_case
    path = team.dir / PUBLISHED_FILE
    ports.files.write_text(path, "bad\n")
    for change in ("A", "B", "A"):
        journal.append_published_row(ports, team, {"change_id": change, "commit": "tip"})
    assert [json.loads(line)["change_id"] for line in ports.files.read_text(path).splitlines()[1:]] == ["A", "B"]


def test_unfinished_member_keeps_exact_proof(landing_case):
    ports, team = landing_case
    member = {"commit": "squash", "change_id": "A", "zone": "app"}
    shared = {"g7_tested": "published", "result_ids": ["id"]}
    journal.save_unfinished_members(ports, team, {}, [member], shared)
    assert json.loads(ports.files.read_text(team.dir / LANDING_FILE)) == member | shared | {"review_commit": "squash"}


@pytest.mark.parametrize(
    "how,reviewed,prior,want",
    [
        ("review-fix", "R", True, "R"),
        ("re-record-fix", "R", True, "R"),
        ("re-record", "A", True, "C"),
        ("re-record", None, True, "old"),
        ("review", None, True, None),
        ("re-record", None, False, None),
    ],
)
def test_save_approval(landing_case, how, reviewed, prior, want):
    ports, team = landing_case
    if prior:
        storage.save_approval(ports, team, "app", "A", "review-fix", None, {"reviewed": "old", "fix": "old diff"})
    fix = {"reviewed": reviewed, "fix": "diff", "fix_request": "one", "fix_tip": "tip"} if reviewed else None
    storage.save_approval(ports, team, "app", "C", how, "A", fix)
    folder = team.dir / "approvals"
    assert not ports.files.exists(folder / "A.json")
    saved = json.loads(ports.files.read_text(folder / "C.json"))
    assert saved.get("reviewed") == want and saved["previous"] == "A"
    if reviewed:
        assert (saved["fix"], saved["fix_request"], saved["fix_tip"]) == ("diff", "one", "tip")
    else:
        assert saved.get("fix") == ("old diff" if want else None)


@pytest.mark.parametrize(
    "header,messages,range_name,expected",
    [
        (
            "base\nWuji-Squash-Of: source\n",
            "Wuji-Request: rwt-b\nWuji-Request: rwt-a\n\x00Wuji-Request: rwt-b\n\x00",
            "base..source",
            ["a", "b"],
        ),
        ("base second\nmerge\n", "Wuji-Request: rwt-merge-wo\n\x00", "base..second", ["merge-wo"]),
        ("base\nWuji-Squash-Of: source\n", "fix: Request: middle), done\n\x00", "base..source", ["middle"]),
        ("base\nWuji-Squash-Of: source\n", "ordinary work\n\x00", "base..source", []),
    ],
    ids=["trailers-sorted-unique", "merge-parent", "request-mid-line", "no-names"],
)
def test_squash_wos(landing_case, header, messages, range_name, expected):
    ports, team = landing_case

    def history(args, folder):
        assert folder == team.repo
        if args[1] == "-1":
            assert args == ["log", "-1", "--format=%P%n%B", "squash"]
            return CommandResult(args, 0, header, "")
        assert args == ["log", "--format=%B%x00", range_name]
        return CommandResult(args, 0, messages, "")

    ports.history_git = history
    assert squash_wos(ports, team.repo, "squash") == expected


@pytest.mark.parametrize(
    "records, sent_back, expected",
    [
        pytest.param([{"commit_id": "A", "zone": "app"}], False, [], id="same-commit"),
        pytest.param([], False, [], id="no-approval"),
        pytest.param(
            [{"commit_id": "A", "zone": "app", "published": True}, {"commit_id": "B", "zone": "app"}],
            False,
            [],
            id="published-member-next-squash",
        ),
        pytest.param([{"commit_id": "B", "zone": "other"}], False, [], id="other-zone"),
        pytest.param(
            [{"commit_id": "B", "zone": "app"}], False, [{"change_id": "X", "zone": "app", "commit": "A"}], id="reworked"
        ),
        pytest.param(
            [{"commit_id": "A", "zone": "app"}], True, [{"change_id": "X", "zone": "app", "commit": "A"}],
            id="sent-back",
        ),
        pytest.param(
            [{"commit_id": "A", "zone": "app", "approved": "2026-12-02T00:00:00+00:00"}],
            True,
            [],
            id="sent-back-answered-equal-time",
        ),
        pytest.param(
            [{"commit_id": "A", "zone": "app", "approved": "2026-12-03T00:00:00+00:00"}],
            True,
            [],
            id="sent-back-answered",
        ),
    ],
)
def test_unapproved_members(landing_case, records, sent_back, expected):
    ports, team = landing_case
    ports.files.ensure_folder(team.dir / "approvals")
    for record in records:
        team.save_record(
            team.dir / "approvals" / f"{record['commit_id']}.json",
            {"approved": "2026-12-01T00:00:00+00:00", "how": "review", "previous": None, **record},
        )
    if sent_back:
        ports.files.ensure_folder(team.dir / "sent-back")
        team.save_record(
            team.dir / "sent-back" / "X.json",
            {
                "change_id": "X",
                "commit_id": "A",
                "zone": "app",
                "findings": [{"where": "src:1", "severity": 1, "what": "wrong result"}],
                "time": "2026-12-02T00:00:00+00:00",
            },
        )
    member = {"change_id": "X", "zone": "app", "commit": "A"}
    assert unapproved_members(ports, team, member) == expected


@pytest.mark.parametrize(
    "approved,times,expected",
    [
        pytest.param("2026-01-01T00:00:00+00:00", {"C": 1767225600}, True, id="equal"),
        pytest.param("2026-01-01T00:00:00+00:00", {"C": 1767225599}, False, id="one-second-earlier"),
        pytest.param("2026-01-01T00:00:00", {"C": 1767225600}, None, id="no-offset"),
        pytest.param("not-iso", {"C": 1767225600}, None, id="not-iso"),
        pytest.param("2026-01-01T00:00:00+00:00", {}, None, id="commit-missing"),
        pytest.param(
            "2026-01-01T00:00:00+00:00", FileNotFoundError(2, "No such file or directory"), None, id="repo-missing"
        ),
    ],
)
def test_made_after_approval(landing_case, approved, times, expected):
    ports, team = landing_case

    def git(request):
        assert request.argv[-4:] == ("show", "-s", "--format=%H %ct", "C")
        if isinstance(times, Exception):
            raise times
        return 0, Result(0, "".join(f"{commit} {stamp}\n" for commit, stamp in times.items()).encode())

    ports.proc.programs["git"] = git
    assert verify.made_after_approval(ports, team, {"approved": approved}, "C") is expected


@pytest.mark.parametrize(
    "earlier",
    [
        None,
        {},
        "bad",
        [None],
        ["bad"],
        [{}],
        [{"commit_id": 1, "zone": "app", "findings": []}],
        [{"commit_id": "c", "zone": 1, "findings": []}],
        [{"commit_id": "c", "zone": "app"}],
        [{"commit_id": "c", "zone": "app", "findings": {}}],
        [{"commit_id": "c", "zone": "app", "findings": ["bad"]}],
        [{"commit_id": "c", "zone": "app", "findings": [{"where": 1, "severity": 2, "what": "x"}]}],
        [{"commit_id": "c", "zone": "app", "findings": [{"where": "x", "what": "x"}]}],
        [{"commit_id": "c", "zone": "app", "findings": [{"where": "x", "severity": 2, "what": 1}]}],
        [{"commit_id": "c", "zone": "app", "findings": []}, None],
    ],
)
def test_damaged_earlier_round_invalidates_record(landing_case, earlier):
    ports, team = landing_case
    ports.files.ensure_folder(team.dir / "sent-back")
    path = team.dir / "sent-back" / "change.json"
    team.save_record(path, {"change_id": "alpha", "zone": "app", "commit_id": "c2", "findings": [], "earlier": earlier})
    assert returns.sent_back_record(ports, path) is None


def test_rounds_keep_file_and_review_order(landing_case):
    ports, team = landing_case
    folder = team.dir / "sent-back"
    assert returns.sent_back_record(ports, folder / "a.json") is None
    assert returns.sent_back_records(ports, team) == []
    assert not ports.files.exists(folder)
    ports.files.ensure_folder(folder)
    ports.files.ensure_folder(team.dir / "approvals")
    older = {"commit_id": "before", "zone": "app", "findings": []}
    first = {"change_id": "z", "commit_id": "one", "zone": "app", "findings": [], "extra": [1]}
    last = {
        "change_id": "a",
        "commit_id": "two",
        "zone": "cli",
        "findings": [{"where": "a:1", "severity": None, "what": "x"}],
    }
    team.save_record(folder / "z.json", last)
    team.save_record(folder / "a.json", first | {"earlier": [older]})
    ports.files.write_text(folder / "b.json", "{")
    team.save_record(team.dir / "approvals" / "a.json", {"approved": "2026-11-16T10:00:00-06:00"})
    assert returns.sent_back_records(ports, team) == [older | {"change_id": "z"}, first, last]


def test_drop_review_clears_zone_and_legacy_records(landing_case):
    ports, team = landing_case
    approvals = team.dir / "approvals"
    ports.files.ensure_folder(approvals)
    ports.files.ensure_folder(team.dir / "sent-back")
    for name, record in {
        "C": {"zone": "app", "commit_id": "C"},
        "old": {"commit_id": "C"},
        "other": {"zone": "web", "commit_id": "B"},
    }.items():
        team.save_record(approvals / f"{name}.json", record)
    path = team.dir / "sent-back" / "ID.json"
    team.save_record(path, {})
    results = team.root / "results/app.jsonl"
    ports.files.ensure_folder(results.parent)
    seed = {"id": "approval-old", "name": "approval", "outcome": "pass", "revision": "C", "scope": "app",
            "at": "1970-01-01T00:01:39Z", "actor": "kong", "evidence": ["land/approvals/C.json"]}
    ports.files.write_text(results, json.dumps(seed) + "\n")
    storage.drop_squash_review(ports, team, "app", "C", "ID")
    assert not ports.files.exists(path)
    assert list(ports.files.glob(approvals, "*.json")) == [approvals / "other.json"]
    rows = [json.loads(line) for line in ports.files.read_text(results).splitlines()]
    assert len(rows) == 2 and rows[0] == seed
    rows[-1].pop("id")
    assert rows[-1] == {"name": "approval", "outcome": "fail", "revision": "C", "scope": "app",
                        "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land",
                        "evidence": ["land/withdrawn/ID.json"], "supersedes": "approval-old"}


@pytest.mark.parametrize("records,commit,expected", [
    pytest.param(
        [{"zone": "app", "commit_id": "C"}], "C",
        [{"name": "approval", "outcome": "fail", "revision": "C", "scope": "app",
          "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/landed.log"],
          "supersedes": "approval-C"}], id="caller-record",
    ),
    pytest.param(
        [{"zone": "app", "commit_id": "C0"}, {"zone": "app", "commit_id": "C1", "previous": "C0"}], "C0",
        [{"name": "approval", "outcome": "fail", "revision": "C0", "scope": "app",
          "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/landed.log"],
          "supersedes": "approval-C0"},
         {"name": "approval", "outcome": "fail", "revision": "C1", "scope": "app",
          "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/landed.log"],
          "supersedes": "approval-C1"}], id="multiple-records",
    ),
    pytest.param(
        [{"zone": "app", "commit_id": "P"}], "C",
        [{"name": "approval", "outcome": "fail", "revision": "C", "scope": "app",
          "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/landed.log"],
          "supersedes": "approval-P"},
         {"name": "approval", "outcome": "fail", "revision": "P", "scope": "app",
          "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/landed.log"],
          "supersedes": "approval-P"}], id="different-commit",
    ),
    pytest.param(
        [], "C",
        [{"name": "approval", "outcome": "fail", "revision": "C", "scope": "app",
          "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/landed.log"]}],
        id="no-record",
    ),
])
def test_drop_approval_records_failures(landing_case, records, commit, expected):
    ports, team = landing_case
    approvals = team.dir / "approvals"
    results = team.root / "results/app.jsonl"
    ports.files.ensure_folder(approvals)
    ports.files.ensure_folder(results.parent)
    seeds = []
    for record in records:
        revision = record["commit_id"]
        team.save_record(approvals / f"{revision}.json", record)
        seeds.append({"id": f"approval-{revision}", "name": "approval", "outcome": "pass", "revision": revision,
                      "scope": "app", "at": "1970-01-01T00:01:39Z", "actor": "kong",
                      "evidence": [f"land/approvals/{revision}.json"]})
    ports.files.write_text(results, "".join(json.dumps(seed) + "\n" for seed in seeds))
    storage.drop_approval(ports, team, "app", commit, "codeteam-land", ["land/landed.log"])
    rows = [json.loads(line) for line in ports.files.read_text(results).splitlines()]
    assert rows[:len(seeds)] == seeds
    new_rows = rows[len(seeds):]
    for row in new_rows:
        row.pop("id")
    assert new_rows == expected
    assert list(ports.files.glob(approvals, "*.json")) == []
