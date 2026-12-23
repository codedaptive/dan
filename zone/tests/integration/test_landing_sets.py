# codechi:test zit
"""Zone checks and landing set records."""
import json
import os
import shlex
import shutil
import subprocess
import unittest
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.adapters.tool_command import run_tool
from dan.fakes.team import RequestTeam
from dan.landing.checks.command import tool_check
from dan.landing.comment_only import entries
from dan.landing.moves.locks import file_lock
from dan.landing.folders import membership, partners, sets
from dan.landing.folders.join_view import join_view
from dan.landing.folders.set_command import cmd_set
from dan.landing.land_files import HOLDS_FILE, SETS_FILE
from dan.landing.landing import batch
from dan.landing.publication import single
from dan.landing.queue import plan
from dan.paths.fault_log import fault_log_path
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



def test_hang_examples():
    assert entries.hang_settings({}) == {"CODETEAM_HANG_WINDOW": "600", "CODETEAM_HANG_CPU_PCT": "1"}
    assert entries.hang_settings({"hang_min": 7, "hang_cpu_pct": 3}) == {"CODETEAM_HANG_WINDOW": "420", "CODETEAM_HANG_CPU_PCT": "3"}
    assert entries.hang_settings({"hang_min": 0.5}) == {"CODETEAM_HANG_WINDOW": "30", "CODETEAM_HANG_CPU_PCT": "1"}
    assert entries.hang_settings({"hang_min": 2.5, "hang_cpu_pct": 0.5}) == {"CODETEAM_HANG_WINDOW": "150", "CODETEAM_HANG_CPU_PCT": "0.5"}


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
    ports.set_partners = partial(partners.set_partners, ports)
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


def test_rename_set_releases_departed_leftover(named_set_case, tmp_path, capsys):
    ports, team, git = named_set_case
    team.zones["api"] = []
    git("branch", "zone/api")
    tree = tmp_path / "leftover"
    tree.mkdir()
    (tree / ".ccting").mkdir()
    team.save_wo({"wo": "WEB", "zone": "web", "workspace": "WEB", "tree": str(tree),
                  "partners": ["app"], "v55_set": "pair", "merge_parents": ["base", "app"]})
    team.save_wo({"wo": "WEB-GIT", "zone": "web", "workspace": "WEB-GIT", "tree": str(team.repo),
                  "partners": ["app"], "v55_set": "pair", "merge_parents": ["base", "app"]})
    ports.history.codeteam_ccwuji = lambda *args, **kwargs: {"base": "base", "partners": []}
    calls = []
    ports.history.release_folder = calls.append
    cmd_set(ports, team, SimpleNamespace(end=False, name="pair", members=["app:APP", "api:API"]))
    output = capsys.readouterr().out.splitlines()
    assert calls == [str(team.repo)]
    assert sum("WEB" in line.split() and str(tree) in line.split() for line in output) == 1
    for wo in ("WEB", "WEB-GIT"):
        assert not {"partners", "v55_set", "merge_parents"} & team.wo(wo).keys()
    saved = json.loads(ports.files.read_text(team.dir / SETS_FILE))
    assert saved["pair"]["members"] == [{"zone": "app", "wo": "APP"}, {"zone": "api", "wo": "API"}]


@pytest.mark.parametrize(
    "wo,merge,cut_partners,expected_exit,refused",
    [
        pytest.param("APP", True, None, 0, False, id="on_merge_pass"),
        pytest.param("APP", False, None, 2, True, id="own_tree_refused"),
        pytest.param("APP", True, ["web"], 2, True, id="cut_on_partner_zone_tip_refused"),
        pytest.param("OTHER", False, None, 0, False, id="outside_set_unchanged"),
    ],
)
def test_tool_check_requires_named_set_merge(named_set_case, wo, merge, cut_partners, expected_exit, refused, capsys):
    ports, team, git = named_set_case
    ports.run_tool = run_tool
    ports.output = print
    ports.error = print
    ports.file_lock = partial(file_lock, ports)

    git("checkout", "zone/app")
    (team.repo / "app").mkdir()
    (team.repo / "app/file").write_text("app\n")
    git("add", "app/file")
    git("commit", "-m", "app side")
    app = team.root / "app-request"
    if cut_partners:
        git("worktree", "add", "-b", f"req/app/rwt-{wo}", str(app), "zone/app")
        git("-C", str(app), "merge", "--no-ff", "-m", "together", "refs/heads/zone/web")
    web = team.root / "web-request"
    git("worktree", "add", "-b", "req/web/rwt-WEB", str(web), "zone/web")
    (web / "web").mkdir()
    (web / "web/file").write_text("web\n")
    git("-C", str(web), "add", "web/file")
    git("-C", str(web), "commit", "-m", "web side")
    team.save_wo({"zone": "web", "wo": "WEB", "tree": str(web), "workspace": "rwt-WEB"})

    if not cut_partners:
        git("worktree", "add", "-b", f"req/app/rwt-{wo}", str(app), "zone/app")
        if merge:
            git("-C", str(app), "merge", "--no-ff", "-m", "together", "refs/heads/req/web/rwt-WEB")
    rec = {"zone": "app", "wo": wo, "tree": str(app), "workspace": f"rwt-{wo}", "paths": ["app"]}
    team.save_wo({**rec, "partners": cut_partners} if cut_partners else rec)
    marker = team.root / "check-ran"
    team.m["land"] = {"check_command": [
        "sh", "-c",
        'touch "$1"; if test -f app/file && test -f web/file; then '
        "printf '{\"exit\":0,\"findings\":[]}'; exit 0; else "
        "printf '{\"exit\":1,\"findings\":[{\"severity\":\"error\",\"path\":\"app/file\",\"line\":1,"
        "\"rule\":\"q1\",\"what\":\"missing web\",\"kind\":\"quality\"}]}'; exit 1; fi",
        "check", str(marker),
    ]}

    result = tool_check(ports, team, app, wo, [])
    output = capsys.readouterr().out
    assert result == expected_exit
    if refused:
        assert "tool-check: REFUSED:" in output
        assert "join APP" in output
        assert not marker.exists()
        assert not (team.dir / "checks/APP.jsonl").exists()
    else:
        assert "join APP" not in output
        assert "join OTHER" not in output
        assert marker.exists()
        assert ("q1" in output) is (not merge)
        rows = (team.dir / "checks" / f"{wo}.jsonl").read_text().splitlines()
        assert [json.loads(row)["exit"] for row in rows] == [expected_exit]


@pytest.mark.parametrize(
    "wo,word,expected",
    [
        pytest.param("APP", "web", ["web/WEB"], id="named"),
        pytest.param("OTHER", "web", ["web"], id="other_request"),
        pytest.param("APP", "web/WEB0", ["web/WEB0"], id="older_qualified_request"),
    ],
)
def test_cut_partners_hold_only_named_orders(named_set_case, wo, word, expected):
    ports, team, _ = named_set_case
    for request in ("WEB0", "WEB"):
        tree = team.root / f"web-request-{request}"
        ports.files.ensure_folder(tree)
        team.save_wo({"zone": "web", "wo": request, "tree": str(tree)})
    assert sets.cut_partners(ports, team, "app", wo, [word]) == expected


@pytest.mark.parametrize("wo", ["APP", "OTHER"], ids=["named", "other_request"])
def test_cut_partners_refuses_unknown_request(named_set_case, wo, capsys):
    ports, team, _ = named_set_case
    with pytest.raises(SystemExit) as error:
        sets.cut_partners(ports, team, "app", wo, ["web/NOPE"])
    assert error.value.code == 3
    assert "web/NOPE" in capsys.readouterr().err


def test_cut_partners_allow_partner_holding_own_unjoined_work(named_set_case):
    ports, team, git = named_set_case
    git("branch", "req/web/rwt-WEB", "zone/web")
    git("checkout", "req/web/rwt-WEB")
    git("commit", "--allow-empty", "-m", "app work\n\nWuji-Zone: app\nWuji-Request: rwt-APP0")
    git("checkout", "main")
    assert sets.cut_partners(ports, team, "app", "OTHER", ["web/WEB"]) == ["web/WEB"]


def test_cut_partners_add_unnamed_members(named_set_case):
    ports, team, git = named_set_case
    members = [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}, {"zone": "core", "wo": "CORE"}]
    team.save_record(team.dir / SETS_FILE, {"trio": {"named": "2026-12-19", "members": members}})
    git("branch", "zone/core", "main")
    git("checkout", "zone/core")
    git("commit", "--allow-empty", "-m", "core fix")
    fix = git("rev-parse", "HEAD")
    git("checkout", "main")
    words = sets.cut_partners(ports, team, "app", "APP", ["web"])
    assert words == ["web", "core"]
    git("merge-base", "--is-ancestor", fix, sets.partner_side(ports, team, words[1]))


@pytest.mark.parametrize(
    "wo,recorded,expected",
    [
        pytest.param("APP", None, (["web/WEB"], ["app", "web"], (
            "pair", [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}], "2026-12-15"
        )), id="named"),
        pytest.param("OTHER", None, ([], ["app"], None), id="other_request"),
        pytest.param("APP", ["web"], (["web/WEB"], ["app", "web"], (
            "pair", [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}], "2026-12-15"
        )), id="bare_zone_word"),
        pytest.param("APP", ["web/WEB0"], (["web/WEB0"], ["app", "web"], (
            "pair", [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}], "2026-12-15"
        )), id="older_qualified_request"),
    ],
)
def test_join_view_holds_only_named_orders(named_set_case, wo, recorded, expected):
    ports, team, _ = named_set_case
    for request in ("WEB0", "WEB"):
        tree = team.root / f"web-request-{request}"
        ports.files.ensure_folder(tree)
        team.save_wo({"zone": "web", "wo": request, "tree": str(tree)})
    rec = {"zone": "app", "wo": wo}
    if recorded is not None:
        rec["partners"] = recorded
    team.save_wo(rec)
    assert join_view(ports, team, rec) == expected


@pytest.mark.parametrize(
    "wo,expected",
    [
        pytest.param("APP", {"name": "pair", "zones": ["app", "web"]}, id="carries_named"),
        pytest.param("OTHER", None, id="carries_none"),
    ],
)
def test_landing_set_only_includes_squash_carrying_named_order(named_set_case, wo, expected):
    ports, team, git = named_set_case
    git("checkout", "zone/app")
    git("commit", "--allow-empty", "-m", f"Request: {wo}")
    source = git("rev-parse", "HEAD")
    git("checkout", "main")
    git("commit", "--allow-empty", "-m", f"squash\n\nWuji-Squash-Of: {source}\nWuji-Change-Id: kkmm")
    git("update-ref", "refs/wuji/squash/app", "HEAD")
    assert membership.landing_set(ports, team, "app") == expected


@pytest.mark.parametrize(
    "case,wo,expected,tokens",
    [
        pytest.param("incomplete", "APP", {}, ("kkmm", "pair", "web"), id="incomplete"),
        pytest.param("held", "APP", {}, ("kkmm", "held", "waiting for review"), id="held"),
        pytest.param("stale", "APP", {}, ("kkmm", "approval stale"), id="stale"),
        pytest.param("alone", "OTHER", {"kkmm": "app"}, ("app", "kkmm", "staged alone", "pair"), id="alone"),
    ],
)
def test_batch_queue_names_left_out_and_staged_alone(named_set_case, capsys, case, wo, expected, tokens):
    ports, team, git = named_set_case
    base = git("rev-parse", "main")
    git("checkout", "zone/app")
    git("commit", "--allow-empty", "-m", f"Request: {wo}")
    source = git("rev-parse", "HEAD")
    git("checkout", "main")
    git("commit", "--allow-empty", "-m", f"squash\n\nWuji-Squash-Of: {source}\nWuji-Change-Id: kkmm")
    commit = git("rev-parse", "HEAD")
    git("update-ref", "refs/wuji/squash/app", commit)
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


@pytest.mark.parametrize(
    "rows,expected",
    [
        pytest.param([{"time": "2026-12-15", "zone": "app", "change_id": "C1", "wos": ["APP"]}], True,
                     id="one_named_published"),
        pytest.param([{"time": "2026-12-15", "zone": "app", "change_id": "C1", "wos": ["APP"]},
                      {"time": "2026-12-15", "zone": "web", "change_id": "W1", "wos": ["WEB"]}], False,
                     id="all_named_published"),
        pytest.param([{"time": "2026-12-15", "zone": "app", "change_id": "C1", "wos": ["APP"]},
                      {"time": "2026-12-15", "zone": "web", "change_id": "W2", "wos": ["OTHER"]}], True,
                     id="later_squash_without_named_order"),
    ],
)
def test_end_set_only_after_all_named_orders_publish(named_set_case, rows, expected):
    ports, team, _ = named_set_case
    path = team.dir / SETS_FILE
    record = {"pair": {"named": "2026-12-15", "members": [
        {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}
    ], "squashed": {"app": "C1", "web": "W1"}}}
    team.save_record(path, record)
    for row in rows:
        ports.files.append(team.dir / PUBLISHED_FILE, json.dumps(row) + "\n")
    single._end_published_set(ports, team, "app")
    assert json.loads(ports.files.read_text(path)) == (record if expected else {})


def test_cut_without_with_includes_all_named_set_partners(named_set_case):
    from dan.adapters.git import GitAdapter
    from dan.landing.wo_trees.cut import _cut_zone_and_partners

    ports, team, git = named_set_case
    ports.git_history = GitAdapter(ports.proc, ports.files, env=ports.env)
    ports.cut_partners = partial(sets.cut_partners, ports)
    team.zones["api"] = []
    git("branch", "zone/api")
    team.save_record(team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": [
        {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}, {"zone": "api", "wo": "API"}
    ]}})
    zone, selected = _cut_zone_and_partners(ports, team, "app", "APP", False, False, None)
    assert zone == "app"
    assert set(selected or []) == {"web", "api"}


def test_squash_sources_handles_large_tip_batch(named_set_case):
    ports, team, git = named_set_case
    base = git("rev-parse", "main")
    fake_tips = [f"{(1 << 156) + index:040x}" for index in range(4000)]
    tips = [base, *fake_tips]
    records = []
    parent = base
    for mark, tip in enumerate(tips, start=1):
        message = f"squash {mark}\n\nWuji-Squash-Of: {tip}\n"
        records.append(
            f"commit refs/heads/zone/app\nmark :{mark}\nauthor Test <test@example.invalid> 1700000000 +0000\n"
            f"committer Test <test@example.invalid> 1700000000 +0000\ndata {len(message.encode())}\n{message}"
            f"from {parent}\n\n"
        )
        parent = f":{mark}"
    imported = ports.proc.run(["git", "fast-import"], cwd=team.repo, stdin="".join(records).encode())
    assert imported.returncode == 0, imported.error_text()

    actual = partners._squash_sources(ports, team.repo, "refs/heads/zone/app")

    assert actual == [base]


def test_squash_sources_stalled_child(named_set_case, tmp_path, monkeypatch, capsys):
    from dan.landing.folders import commit_objects

    ports, team, git = named_set_case
    ports.home = tmp_path
    base = git("rev-parse", "main")
    git("checkout", "zone/app")
    git("commit", "--allow-empty", "-m", f"squash\n\nWuji-Squash-Of: {base}")
    real_git = shutil.which("git")
    wrapper = tmp_path / "git"
    wrapper.write_text(f'#!/bin/sh\nif [ "$1" = cat-file ]; then exec sleep 20; fi\nexec {shlex.quote(real_git)} "$@"\n')
    wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(commit_objects, "DEADLINE_S", 1)
    branch = "refs/heads/zone/app"
    with pytest.raises(SystemExit) as error:
        partners._squash_sources(ports, team.repo, branch)
    assert error.value.code == 1
    stderr = capsys.readouterr().err
    assert "git cat-file" in stderr and branch in stderr
    lines = fault_log_path(ports.home).read_text().splitlines()
    assert len(lines) == 1
    assert "git cat-file" in json.loads(lines[0])["reason"]
