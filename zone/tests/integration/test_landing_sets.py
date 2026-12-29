# codechi:test zit
"""Zone checks and landing set records."""
import json
import subprocess
import unittest
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.fakes.team import RequestTeam
from dan.landing.comment_only import entries
from dan.landing.folders import membership
from dan.landing.land_files import HOLDS_FILE, RETIRED_SETS_DIR, SETS_FILE
from dan.landing.landing import batch
from dan.landing.queue import plan
from dan.landing.shared.records import save_record
from dan.paths.landing import PUBLISHED_FILE
from dan.program.wujiflow import workflow
from dan.testing.landing_folders import folder_case


class Checks(unittest.TestCase):
    def test_make_has_check(self):
        for row_id, code, output, expected in [
            ("success", 0, "", True),
            ("no_rule", 2, "make: No rule to make target 'check'.", False),
            ("broken_is_still_a_check", 2, "syntax error", True),
        ]:
            with self.subTest(row=row_id):
                self.assertIs(plan.make_has_check(code, output), expected)
                print(f"PASS {row_id}")

    def test_has_zone_check_manifest_or_make(self):
        self.assertEqual([plan.has_zone_check("", False), plan.has_zone_check("/pc", False),
                          plan.has_zone_check("", True)], [False, True, True])

    def test_zone_check_steps(self):
        for row_id, zones, names, check, expected in [
            ("worked_example_and_deduplication", {"A": ["a", "shared"], "B": ["b", "shared"]}, ["A", "B"], "/pc",
             [("compile A (a)", "ZONE_CHECK=1 ZONE_CHECK_CMD=/pc /zt check a"),
              ("compile A (shared)", "ZONE_CHECK=1 ZONE_CHECK_CMD=/pc /zt check shared"),
              ("compile B (b)", "ZONE_CHECK=1 ZONE_CHECK_CMD=/pc /zt check b")]),
            ("empty_command_and_missing_zone", {"A": ["a"]}, ["missing", "A"], "",
             [("compile A (a)", "ZONE_CHECK=1 ZONE_CHECK_CMD='' /zt check a")]),
            ("no_zones", {"A": ["a"]}, [], "", []),
        ]:
            with self.subTest(row=row_id):
                self.assertEqual(plan.zone_check_steps(zones, names, "/zt", check), expected)

class Sets(unittest.TestCase):
    def test_queue_entry(self):
        one = {"wos": ["one"], "wo": "one", "tip": "t1", "base": "base", "zones": ["A", "B"],
               "queued": "now", "state": "waiting", "review": "pending"}
        cases = [
            ("no_members", {}, one),
            ("one_member", {"members": [("one", "t1")]}, one),
            ("set", {"members": [("one", "t1"), ("two", "t2")]},
             {"wos": ["one", "two"], "wo": "one", "tip": "t1", "tips": [["one", "t1"], ["two", "t2"]],
              "base": "base", "zones": ["A", "B"], "queued": "now", "state": "waiting", "review": "pending"}),
            ("files_owe_integration", {"files": ["src/a.py"]},
             {**one, "integration": "owed", "files": ["src/a.py"]}),
        ]
        for row_id, kwargs, expected in cases:
            with self.subTest(row=row_id):
                self.assertEqual(entries.queue_entry("one", "t1", "base", ["B", "A"], "now", **kwargs), expected)
                print(f"PASS {row_id}")

    def test_entry_members_both_shapes(self):
        self.assertEqual(entries.entry_members({"wo": "one", "tip": "t1"}), [("one", "t1")])
        self.assertEqual(entries.entry_members({"tips": [["one", "t1"], ["two", "t2"]]}), [("one", "t1"), ("two", "t2")])

    def test_merge_chain(self):
        cases = [
            ("all", [("one", "t1"), ("two", "t2")], [("m1", []), ("m2", [])],
             ([("one", "m1"), ("two", "m2")], [], None)),
            ("conflict", [("one", "t1"), ("two", "t2"), ("three", "t3")],
             [("m1", []), (None, ["b/file"])], ([], ["b/file"], "two")),
        ]
        for row_id, members, replies, expected in cases:
            with self.subTest(row=row_id):
                merge = Mock(side_effect=replies)
                self.assertEqual(entries.merge_chain("old", members, merge), expected)
                self.assertEqual(merge.call_args_list, [call("old", "one", "t1"), call("m1", "two", "t2")])
                print(f"PASS {row_id}")

    def test_units_to_rerun_unique_in_member_order(self):
        self.assertEqual(entries.units_to_rerun({"A": ["a"], "B": ["b"]},
            [("B", ["b/x"]), ("A", ["a/x"]), ("B", ["b/y"]), ("A", ["else/x"])]), ["B", "A"])



@pytest.mark.parametrize("config,expected", [
    pytest.param({}, {"CODETEAM_HANG_WINDOW": "600", "CODETEAM_HANG_CPU_PCT": "1"}, id="defaults"),
    pytest.param({"hang_min": 7, "hang_cpu_pct": 3}, {"CODETEAM_HANG_WINDOW": "420", "CODETEAM_HANG_CPU_PCT": "3"}, id="configured"),
    pytest.param({"hang_min": 0.5}, {"CODETEAM_HANG_WINDOW": "30", "CODETEAM_HANG_CPU_PCT": "1"}, id="half-minute"),
    pytest.param({"hang_min": 2.5, "hang_cpu_pct": 0.5}, {"CODETEAM_HANG_WINDOW": "150", "CODETEAM_HANG_CPU_PCT": "0.5"}, id="fractional"),
])
def test_hang_examples(config, expected):
    assert entries.hang_settings(config) == expected


def test_units_pass_codes():
    assert entries.units_pass([]) is True
    assert entries.units_pass([0, 0]) is True
    assert entries.units_pass([0, 1]) is False
    assert entries.units_pass([0, 2]) is False


@pytest.fixture
def named_set_case(tmp_path):
    ports = folder_case()
    ports.files = LocalFiles()
    ports.proc = ProcAdapter()
    ports.history = workflow(files=ports.files, proc=ports.proc, clock=ports.clock)
    ports.history_git = ports.history._git
    ports.request_partners = partial(membership.request_partners, ports)
    ports.zone_set = partial(membership.zone_set, ports)
    team = RequestTeam(ports, root=tmp_path)
    team.zones = {"app": [], "web": []}

    def git(*args):
        return subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
            cwd=team.repo, check=True, capture_output=True, text=True,
        ).stdout.strip()

    git("init", "-b", "main")
    git("commit", "--allow-empty", "-m", "base")
    git("branch", "zone/app")
    git("branch", "zone/web")
    members = [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]
    team.save_record(team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": members}})
    return ports, team, git


@pytest.mark.parametrize(
    "wo,joined,expected",
    [
        pytest.param("APP", False, {"name": "pair", "zones": ["app", "web"]}, id="carries_named"),
        pytest.param("OTHER", False, None, id="carries_none"),
        pytest.param("APP-recut", True, {"name": "pair", "zones": ["app", "web"]}, id="recut_joined_member_bound"),
    ],
)
def test_landing_set_only_includes_squash_carrying_named_order(named_set_case, wo, joined, expected):
    ports, team, git = named_set_case
    ports.git_history = GitAdapter(ports.proc, ports.files, env=ports.environment())
    git("checkout", "zone/app")
    git("commit", "--allow-empty", "-m", f"Request: {wo}")
    source = git("rev-parse", "HEAD")
    if joined:
        team.save_wo({"wo": "APP", "zone": "app", "workspace": "rwt-APP",
                      "joined": "2026-12-23T00:00:00", "joined_tip": source})
    git("checkout", "main")
    git("commit", "--allow-empty", "-m", f"squash\n\nWuji-Squash-Of: {source}\nWuji-Change-Id: kkmm")
    git("update-ref", "refs/wuji/squash/app", "HEAD")
    assert membership.landing_set(ports, team, "app") == expected


def test_zone_set_ignores_retired_set(named_set_case):
    ports, team, _ = named_set_case
    record = {"named": "2026-12-15", "g4": None, "members": [
        {"zone": "app", "wo": "APP", "outcome": "released"},
        {"zone": "web", "wo": "WEB", "outcome": "kept"},
    ]}
    ports.files.ensure_folder(team.dir / RETIRED_SETS_DIR)
    save_record(ports, team.dir / RETIRED_SETS_DIR / "pair.retired.json", record)
    save_record(ports, team.dir / SETS_FILE, {})
    assert membership.zone_set(ports, team, "app") is None


@pytest.mark.parametrize(
    "case,wo,expected,tokens",
    [
        pytest.param("incomplete", "APP", {}, ("kkmm", "pair", "web"), id="incomplete"),
        pytest.param("retired-incomplete", "APP", {}, ("kkmm", "pair", "web"), id="retired-incomplete"),
        pytest.param("held", "APP", {}, ("kkmm", "held", "waiting for review"), id="held"),
        pytest.param("stale", "APP", {}, ("kkmm", "approval stale"), id="stale"),
        pytest.param("alone", "OTHER", {"kkmm": "app"}, ("app", "kkmm", "staged alone", "pair"), id="alone"),
    ],
)
def test_batch_queue_names_left_out_and_staged_alone(named_set_case, capsys, case, wo, expected, tokens):
    ports, team, git = named_set_case
    base = git("rev-parse", "main")
    git("checkout", "zone/app")
    message = f"work\n\nWuji-Request: rwt-{wo}" if case == "retired-incomplete" else f"Request: {wo}"
    git("commit", "--allow-empty", "-m", message)
    source = git("rev-parse", "HEAD")
    git("checkout", "main")
    git("commit", "--allow-empty", "-m", f"squash\n\nWuji-Squash-Of: {source}\nWuji-Change-Id: kkmm")
    commit = git("rev-parse", "HEAD")
    git("update-ref", "refs/wuji/squash/app", commit)
    if case == "retired-incomplete":
        record = {"named": "2026-12-15", "g4": None, "members": [
            {"zone": "app", "wo": "APP", "outcome": "released"},
            {"zone": "web", "wo": "WEB", "outcome": "kept"},
        ]}
        ports.files.ensure_folder(team.dir / RETIRED_SETS_DIR)
        save_record(ports, team.dir / RETIRED_SETS_DIR / "pair.retired.json", record)
        save_record(ports, team.dir / SETS_FILE, {})
    if case in ("held", "stale"):
        team.save_record(team.dir / SETS_FILE, {})
    if case == "held":
        team.save_record(team.dir / HOLDS_FILE, {"kkmm": {"zone": "app", "by": "guard", "at": "2026-01-01", "because": "waiting for review"}})
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals" / "app.json", {
        "zone": "app", "commit_id": base if case == "stale" else commit,
        "approved": "2999-01-01T00:00:00+00:00" if case == "stale" else "2026-01-01T00:00:00+00:00",
    })
    assert batch.batch_queue(ports, team) == expected
    assert any(all(token in line for token in tokens) for line in capsys.readouterr().out.splitlines())


@pytest.mark.parametrize("method,all_members", [
    pytest.param("publish", False, id="one-member-published"),
    pytest.param("publish", True, id="all-members-published"),
    pytest.param("accept", True, id="all-members-accepted"),
])
def test_publication_keeps_set_and_member_partners(named_set_case, capsys, method, all_members):
    from dan.fakes.clock import FakeClock
    from dan.landing.documents.jobs import DocumentationJobs
    from dan.landing.positions.guard import POSITIONS_FILE, cmd_accept_positions
    from dan.landing.publication.followups import close_published_fixes, commit_header
    from dan.landing.publication.rows import published_row
    from dan.landing.publication.single import publish_landing

    ports, team, git = named_set_case
    ports.clock = FakeClock(1800000000)
    ports.git_history = GitAdapter(ports.proc, ports.files, env=ports.env)
    ports.published_row = partial(published_row, ports)
    ports.commit_header = partial(commit_header, ports)
    ports.close_published_fixes = partial(close_published_fixes, ports)
    ports.output = ports.error = print
    ports.docs_queue = partial(DocumentationJobs, ports.files, ports.clock)
    team.save_record(team.dir / SETS_FILE, {"pair": {"named": "2026-12-15T00:00:00+00:00", "members": [
        {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"},
    ]}})
    records = [
        {"zone": zone, "wo": wo, "workspace": wo, "tree": str(team.root / wo),
         "partners": [partner], "v55_set": "pair", "merge_parents": ["base", partner]}
        for zone, wo, partner in (("app", "APP", "web"), ("web", "WEB", "app"))
    ]
    for record in records:
        team.save_wo(record)
    before = ports.files.read_text(team.dir / SETS_FILE)
    capsys.readouterr()
    members = [("app", "APP", "C1")]
    if all_members:
        members.append(("web", "WEB", "W1"))
    for zone, wo, change in members:
        old = git("rev-parse", "main")
        git("checkout", f"zone/{zone}")
        git("commit", "--allow-empty", "-m", f"Request: {wo}")
        source = git("rev-parse", "HEAD")
        git("checkout", "main")
        git("commit", "--allow-empty", "-m",
            f"squash\n\nWuji-Squash-Of: {source}\nWuji-Change-Id: {change}\nWuji-Zone: {zone}")
        target = git("rev-parse", "main")
        team.save_record(team.dir / POSITIONS_FILE, {
            "refs": {"refs/heads/main": old if method == "accept" else target},
        })
        if method == "accept":
            cmd_accept_positions(ports, team, None)
        else:
            rec = {"zone": zone, "commit": target, "position": target, "change_id": change,
                   "base": old, "changed": []}
            publish_landing(ports, team, change, rec, team.repo, recheck=False, published=target, moves=False)

    output = capsys.readouterr().out
    rows = [json.loads(line) for line in ports.files.read_text(team.dir / PUBLISHED_FILE).splitlines()]
    assert [(row["zone"], row["wos"]) for row in rows] == [(zone, [wo]) for zone, wo, _ in members]
    assert ports.files.read_text(team.dir / SETS_FILE) == before
    assert [team.wo(record["wo"]) for record in records] == records
    assert "set pair: ended" not in output
    assert "taken out of the set" not in output
