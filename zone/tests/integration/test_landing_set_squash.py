# codechi:test zit
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.approval.squash import cmd_squash
from dan.landing.checks.command import tool_check
from dan.landing.folders.zit import cmd_zit
from dan.landing.review.records import read_landing_rows
from test_landing_sets_held import make_held_set_case


@pytest.fixture
def set_case(tmp_path, monkeypatch):
    ports, team, git, repo, app, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin"
    )
    web_tip = git(web, "rev-parse", "HEAD")
    git(web, "merge", "--no-edit", git(app, "rev-parse", "HEAD"))
    assert tool_check(ports, team, app, "APP", []) == 0
    assert tool_check(ports, team, web, "WEB", []) == 0
    app_tree = git(app, "rev-parse", "HEAD:app")
    tree = subprocess.run(["git", "mktree"], cwd=repo, input=f"040000 tree {app_tree}\tapp\n",
                          check=True, capture_output=True, text=True).stdout.strip()
    app_tip = git(repo, "commit-tree", tree, "-p", git(repo, "rev-parse", "main"), "-m", "app work")
    git(repo, "update-ref", "refs/heads/zone/app", app_tip)
    git(repo, "update-ref", "refs/heads/zone/web", web_tip)
    tool = tmp_path / "external-bin"
    tool.mkdir()
    runner = tool / "zone-tool"
    runner.write_text('#!/bin/sh\ntouch "$(dirname "$0")/ran"\nshift 9\nexec "$@"\n')
    runner.chmod(0o755)
    ports.here = tool
    for lane in team.m["lanes"]:
        lane["test"] = "test -f app/file && test -f web/file"
    return ports, team, git, repo


class Jin:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def prove(self, folder, *, level, base=None, env=None):
        self.calls.append(folder)
        has_both = all((folder / name / "file").is_file() for name in ("app", "web"))
        failed = self.fail or not has_both
        return {"exit": 3 if failed else 0, "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
                "tests": [{"test": "set", "result_id": "set-result", "outcome": "fail" if failed else "pass",
                           "seconds": 0, "answered": True, "disputed": False}],
                "refusal": None, "findings": [], "feedback": []}


@pytest.mark.parametrize("jin", [0, 2])
@pytest.mark.parametrize("outcome", ["pass", "fail", "no-merge"])
def test_set_zit(set_case, monkeypatch, capsys, jin, outcome):
    ports, team, git, repo = set_case
    team.m["land"]["jin"] = jin
    ports.jin = Jin(fail=outcome == "fail")
    if outcome == "fail" and jin == 0:
        for lane in team.m["lanes"]:
            lane["test"] += " && false"
    refresh = ports.history.refresh_with
    merged = []

    def refresh_set(folder, partners, **kwargs):
        if partners and outcome == "no-merge":
            return None, ()
        answer = refresh(folder, partners, **kwargs)
        if partners:
            merged.append(answer)
        return answer

    monkeypatch.setattr(ports.history, "refresh_with", refresh_set)
    origin = git(repo, "rev-parse", "main")
    for zone, partner in (("app", "web"), ("web", "app")):
        before = len(read_landing_rows(team, ports=ports))
        try:
            cmd_zit(ports, team, SimpleNamespace(zone=zone, fresh=False))
        except SystemExit as stopped:
            exit_code = stopped.code
        else:
            exit_code = 0
        assert exit_code == (0 if outcome == "pass" else 3)
        output = capsys.readouterr().out
        rows = read_landing_rows(team, ports=ports)[before:]
        if outcome == "no-merge":
            assert not rows
            assert not ports.jin.calls
            assert not (ports.here / "ran").exists()
            continue
        assert ("PASS" if outcome == "pass" else "FAIL") in output
        assert len(rows) == 1
        row = rows[0]
        assert row["zit"] == f"zone/{zone}"
        assert row.get("tip") == git(repo, "rev-parse", f"zone/{zone}")
        assert row.get("with") == {partner: git(repo, "rev-parse", f"zone/{partner}")}
        assert row["commit"] == merged[-1][0]
        assert row.get("origin") == origin
        assert row.get("passed") is (outcome == "pass")
        git(repo, "merge-base", "--is-ancestor", git(repo, "rev-parse", f"zone/{zone}"), row["commit"])
        git(repo, "merge-base", "--is-ancestor", row["with"][partner], row["commit"])
        if jin == 2:
            assert row["result_ids"] == ["set-result"]
    if outcome == "pass":
        for zone in ("app", "web"):
            cmd_squash(ports, team, SimpleNamespace(zone=zone, message=None, fixes=[]))
            assert ports.git_history.refs(str(repo), (f"refs/wuji/squash/{zone}",))


def test_lone_zit_does_not_carry_set_pass(set_case):
    from dan.landing.land_files import SETS_FILE
    from dan.landing.shared.records import save_record

    ports, team, git, repo = set_case
    team.m["land"]["jin"] = 0
    team.m["lanes"][0]["test"] = "true"
    team.log({"zit": "zone/app", "commit": git(repo, "rev-parse", "zone/app"), "passed": True,
              "with": {"web": git(repo, "rev-parse", "zone/web")}})
    save_record(ports, team.dir / SETS_FILE, {})
    cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    assert (ports.here / "ran").exists()
    rows = read_landing_rows(team, ports=ports)
    assert len(rows) == 2
    assert rows[-1]["passed"] is True and "with" not in rows[-1]


@pytest.mark.parametrize("jin", [0, 2])
@pytest.mark.parametrize("case", ["fresh", "outside-partner", "missing", "lone", "failed", "partners", "partner-moved", "origin-moved", "rework-moved", "not-in-set"])
def test_set_member_squash(set_case, capsys, jin, case):
    ports, team, git, repo = set_case
    team.m["land"]["jin"] = jin
    web = git(repo, "rev-parse", "zone/web")
    origin = git(repo, "rev-parse", "main")
    partners = {"web": web}
    if case == "outside-partner":
        git(repo, "update-ref", "refs/heads/zone/other", origin)
        tip = git(repo, "rev-parse", "zone/app")
        tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
        joined = git(repo, "commit-tree", tree, "-p", tip, "-m", "outside work\n\nWuji-Request: OUT")
        git(repo, "update-ref", "refs/heads/zone/app", joined)
        team.save_wo({"wo": "OUT", "zone": "app", "joined": joined, "partners": ["other"]})
    merge, _ = ports.history.refresh_with(team.root / "zwt/app", ("web",))
    ports.history.refresh_with(team.root / "zwt/app", ())
    if case == "outside-partner":
        partners["other"] = origin
    row = {"zit": "zone/app", "commit": merge, "with": partners, "origin": origin, "passed": True}
    args = SimpleNamespace(zone="app", message=None, fixes=[])
    if case == "not-in-set":
        from dan.landing.land_files import SETS_FILE
        from dan.landing.shared.records import save_record
        save_record(ports, team.dir / SETS_FILE, {})
    if case != "missing":
        if case == "lone":
            del row["with"]
        if case == "failed":
            row["passed"] = False
        if case == "partners":
            row["with"] = {"other": web}
        team.log(row)
    if case == "rework-moved":
        cmd_squash(ports, team, args)
        capsys.readouterr()
    if case in ("partner-moved", "rework-moved", "origin-moved"):
        tip = origin if case == "origin-moved" else web
        tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
        moved = git(repo, "commit-tree", tree, "-p", tip, "-m", "moved")
        git(repo, "update-ref", "refs/heads/main" if case == "origin-moved" else "refs/heads/zone/web", moved)
    ref = "refs/wuji/squash/app"
    before = ports.git_history.refs(str(repo), (ref,))
    if case in ("fresh", "outside-partner", "not-in-set"):
        cmd_squash(ports, team, args)
        assert ports.git_history.refs(str(repo), (ref,)) != before
        assert "squash " in capsys.readouterr().out
    else:
        with pytest.raises(SystemExit) as stopped:
            cmd_squash(ports, team, args)
        assert stopped.value.code == 3
        output = capsys.readouterr().out
        assert "zit app" in output
        assert "squash " not in output and "rework " not in output
        assert ports.git_history.refs(str(repo), (ref,)) == before
