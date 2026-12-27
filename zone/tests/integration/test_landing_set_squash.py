# codechi:test zit
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.approval.squash import cmd_squash
from dan.landing.checks.command import tool_check
from dan.landing.folders.retirement import retire_request
from dan.landing.folders.zit import cmd_zit
from dan.landing.review.records import read_landing_rows
from test_landing_sets_held import make_held_set_case


@pytest.fixture
def set_case(tmp_path, monkeypatch):
    ports, team, git, repo, app, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin"
    )
    team.m["heads_remote"] = "none"
    web_tip = git(web, "rev-parse", "HEAD")
    if "Wuji-Request: rwt-WEB" not in git(web, "log", "-1", "--format=%B", web_tip) and "Wuji-Request: WEB" not in git(web, "log", "-1", "--format=%B", web_tip):
        web_tip = git(repo, "commit-tree", git(repo, "rev-parse", f"{web_tip}^{{tree}}"),
                      "-p", git(repo, "rev-parse", "main"), "-m", "web work\n\nWuji-Request: WEB")
    git(web, "merge", "--no-edit", git(app, "rev-parse", "HEAD"))
    team.save_wo({**team.wo("WEB"), "base": git(web, "rev-list", "--merges", "-n", "1", "HEAD")})
    assert tool_check(ports, team, app, "APP", []) == 0
    assert tool_check(ports, team, web, "WEB", []) == 0
    app_tree = git(app, "rev-parse", "HEAD:app")
    tree = subprocess.run(["git", "mktree"], cwd=repo, input=f"040000 tree {app_tree}\tapp\n",
                          check=True, capture_output=True, text=True).stdout.strip()
    app_tip = git(repo, "commit-tree", tree, "-p", git(repo, "rev-parse", "main"), "-m", "app work\n\nWuji-Request: APP")
    git(repo, "update-ref", "refs/heads/zone/app", app_tip)
    git(repo, "update-ref", "refs/heads/zone/web", web_tip)
    for wo in ("APP", "WEB"):
        retire_request(ports, team, {**team.wo(wo), "joined": "2026-12-23T00:00:00"}, "join", quiet=True)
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
    def __init__(self, fail=False, names=("app", "web")):
        self.calls = []
        self.fail = fail
        self.names = names

    def prove(self, folder, *, level, base=None, env=None):
        self.calls.append(folder)
        has_both = all((folder / name / "file").is_file() for name in self.names)
        failed = self.fail or not has_both
        return {"exit": 3 if failed else 0, "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
                "tests": [{"test": "set", "result_id": "set-result", "outcome": "fail" if failed else "pass",
                           "seconds": 0, "answered": True, "disputed": False}],
                "refusal": None, "findings": [], "feedback": []}


@pytest.mark.parametrize("jin", [0, 2])
@pytest.mark.parametrize("outcome", ["pass", "fail", "no-merge", "unnamed", "named-joins"])
def test_set_zit(set_case, monkeypatch, capsys, jin, outcome):
    ports, team, git, repo = set_case
    team.m["land"]["jin"] = jin
    if outcome in ("unnamed", "named-joins"):
        tip = git(repo, "rev-parse", "zone/app")
        tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
        tip = git(repo, "commit-tree", tree, "-p", git(repo, "rev-parse", "main"), "-m", "unrelated work")
        if outcome == "named-joins":
            tip = git(repo, "commit-tree", tree, "-p", tip, "-m", "named work\n\nWuji-Request: APP")
        git(repo, "update-ref", "refs/heads/zone/app", tip)
    if outcome == "unnamed":
        team.m["lanes"][0]["test"] = "test -f app/file"
    ports.jin = Jin(fail=outcome == "fail", names=("app",) if outcome == "unnamed" else ("app", "web"))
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
    for zone, partner in (("app", "web"),) if outcome in ("unnamed", "named-joins") else (("app", "web"), ("web", "app")):
        before = len(read_landing_rows(team, ports=ports))
        try:
            cmd_zit(ports, team, SimpleNamespace(zone=zone, fresh=False))
        except SystemExit as stopped:
            exit_code = stopped.code
        else:
            exit_code = 0
        assert exit_code == (5 if outcome == "unnamed" else 3 if outcome in ("fail", "no-merge") else 0)
        output = capsys.readouterr().out
        rows = read_landing_rows(team, ports=ports)[before:]
        if outcome == "unnamed":
            assert any(line.startswith("zit app: REFUSED:") and all(word in line for word in ("pair", "APP", "WEB"))
                       for line in output.splitlines())
            assert not rows and not merged and not ports.jin.calls
            assert not (ports.here / "ran").exists()
            continue
        if outcome == "no-merge":
            assert not rows
            assert not ports.jin.calls
            assert not (ports.here / "ran").exists()
            continue
        assert ("FAIL" if outcome == "fail" else "PASS") in output
        assert len(rows) == 1
        row = rows[0]
        assert row["zit"] == f"zone/{zone}"
        assert row.get("tip") == git(repo, "rev-parse", f"zone/{zone}")
        assert row.get("passed") is (outcome != "fail")
        assert row.get("with") == {partner: git(repo, "rev-parse", f"zone/{partner}")}
        assert row["commit"] == merged[-1][0]
        assert row.get("origin") == origin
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
@pytest.mark.parametrize("case", ["fresh", "recut-member-found", "joined-tip-preferred", "ref-gone-not-member", "prefix-name-not-member", "same-change-id-unjoined-refused", "tip-off-zone-not-member", "tip-on-base-not-member", "outside-partner", "mixed-fresh", "mixed-edges-moved", "all-at-base", "lone-unmet", "behind-base", "missing-at-base", "missing-off-base", "behind-base-missing", "missing", "lone", "failed", "partners", "partner-moved", "partner-changed", "origin-moved", "rework-moved", "not-in-set", "unnamed-lone", "unnamed-merge", "unnamed-stale", "unnamed-missing"])
def test_set_member_squash(set_case, capsys, jin, case):
    ports, team, git, repo = set_case
    team.m["land"]["jin"] = jin
    web = git(repo, "rev-parse", "zone/web")
    origin = git(repo, "rev-parse", "main")
    partners = {"web": web}
    if case in ("recut-member-found", "joined-tip-preferred", "ref-gone-not-member", "prefix-name-not-member",
                "same-change-id-unjoined-refused", "tip-off-zone-not-member", "tip-on-base-not-member"):
        from dan.landing.land_files import SETS_FILE
        from dan.landing.shared.records import save_record

        tip = git(repo, "rev-parse", "zone/app")
        git(repo, "update-ref", "-d", "refs/heads/req/app/rwt-APP")
        if case == "prefix-name-not-member":
            tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
            tip = git(repo, "commit-tree", tree, "-p", origin, "-m", "app work\n\nWuji-Request: rwt-APP-b")
            git(repo, "update-ref", "refs/heads/zone/app", tip)
        else:
            sets = json.loads(ports.files.read_text(team.dir / SETS_FILE))
            sets["pair"]["members"][0]["wo"] = "APP-b"
            save_record(ports, team.dir / SETS_FILE, sets)
        rec = {"wo": "APP-b", "zone": "app", "workspace": "rwt-APP-b", "joined": "2026-12-23T00:00:00"}
        if case == "joined-tip-preferred":
            rec["joined_tip"] = tip
        if case == "tip-on-base-not-member":
            rec["joined_tip"] = origin
        if case == "same-change-id-unjoined-refused":
            del rec["joined"]
            tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
            change = "Wuji-Change-Id: unolzkpykzwyxxqluuomttzyymqlnxwk"
            tip = git(repo, "commit-tree", tree, "-p", origin, "-m", f"app work\n\nWuji-Request: rwt-APP\n{change}")
            git(repo, "update-ref", "refs/heads/zone/app", tip)
            team.save_wo(rec)
            git(repo, "update-ref", "refs/heads/req/app/rwt-APP-b", tip)
        else:
            team.save_wo(rec)
            retire_request(ports, team, rec, "join", quiet=True)
            git(repo, "update-ref", "-d", "refs/heads/req/app/rwt-APP-b")
        if case in ("recut-member-found", "prefix-name-not-member"):
            git(repo, "update-ref", "refs/heads/req/app/rwt-APP-b", tip)
        if case in ("tip-off-zone-not-member", "joined-tip-preferred"):
            tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
            off = git(repo, "commit-tree", tree, "-p", tip, "-m", "app work\n\nWuji-Request: rwt-APP-b")
            git(repo, "update-ref", "refs/heads/req/app/rwt-APP-b", off)
    if case.startswith("unnamed-"):
        tip = git(repo, "rev-parse", "zone/app")
        tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
        tip = git(repo, "commit-tree", tree, "-p", origin, "-m", "unrelated work")
        git(repo, "update-ref", "refs/heads/zone/app", tip)
    if case in ("outside-partner", "mixed-fresh", "mixed-edges-moved"):
        git(repo, "update-ref", "refs/heads/zone/other", origin)
        tip = git(repo, "rev-parse", "zone/app")
        tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
        joined = git(repo, "commit-tree", tree, "-p", tip, "-m", "outside work\n\nWuji-Request: OUT")
        git(repo, "update-ref", "refs/heads/zone/app", joined)
        team.save_wo({"wo": "OUT", "zone": "app", "joined": joined, "partners": ["other"]})
    if case in ("all-at-base", "missing-at-base"):
        git(repo, "update-ref", "refs/heads/zone/web", origin)
    merge, _ = ports.history.refresh_with(team.root / "zwt/app", ("web",))
    ports.history.refresh_with(team.root / "zwt/app", ())
    if case == "outside-partner":
        partners["other"] = origin
    if case in ("mixed-fresh", "mixed-edges-moved"):
        git(repo, "update-ref", "refs/heads/zone/edges", web)
        partners["edges"] = web
    row = {"zit": "zone/app", "commit": merge, "with": partners, "origin": origin, "passed": True}
    if case in ("all-at-base", "lone-unmet", "behind-base", "unnamed-lone", "unnamed-stale"):
        tip = git(repo, "rev-parse", "zone/app")
        row = {"zit": "zone/app", "commit": tip, "tip": tip, "passed": True}
    if case == "unnamed-stale":
        app_sub = git(repo, "rev-parse", f"{tip}:app")
        mktree = lambda listing: subprocess.run(["git", "mktree"], cwd=repo, input=listing, check=True,
                                                capture_output=True, text=True).stdout.strip()
        sub = mktree(f"100644 blob {git(repo, 'rev-parse', f'{tip}:app/file')}\tfile\n040000 tree {app_sub}\tmore\n")
        changed = git(repo, "commit-tree", mktree(f"040000 tree {sub}\tapp\n"), "-p", tip, "-m", "unrelated change")
        git(repo, "update-ref", "refs/heads/zone/app", changed)
    if case in ("missing-at-base", "missing-off-base", "behind-base-missing"):
        row.update(commit=git(repo, "rev-parse", "zone/app"), **{"with": {}})
    if case in ("behind-base", "behind-base-missing"):
        origin = web
        git(repo, "update-ref", "refs/heads/main", origin)
        if case == "behind-base-missing":
            row["origin"] = origin
    args = SimpleNamespace(zone="app", message=None, fixes=[])
    if case == "not-in-set":
        from dan.landing.land_files import SETS_FILE
        from dan.landing.shared.records import save_record
        save_record(ports, team.dir / SETS_FILE, {})
        row["tip"] = git(repo, "rev-parse", "zone/app")
    if case not in ("missing", "unnamed-missing"):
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
    if case in ("partner-moved", "partner-changed", "rework-moved", "origin-moved"):
        tip = origin if case == "origin-moved" else web
        tree = git(repo, "rev-parse", f"{tip}^{{tree}}")
        if case in ("partner-changed", "rework-moved"):
            folder = team.root / "wo/web/rwt-WEB"
            (folder / "web/extra").write_text("changed\n")
            git(folder, "add", "web/extra")
            tree = git(folder, "write-tree")
        moved = git(repo, "commit-tree", tree, "-p", tip, "-m", "moved")
        git(repo, "update-ref", "refs/heads/main" if case == "origin-moved" else "refs/heads/zone/web", moved)
    if case == "mixed-edges-moved":
        tree = git(repo, "rev-parse", f"{web}^{{tree}}")
        moved = git(repo, "commit-tree", tree, "-p", web, "-m", "edges moved")
        git(repo, "update-ref", "refs/heads/zone/edges", moved)
    ref = "refs/wuji/squash/app"
    before = ports.git_history.refs(str(repo), (ref,))
    if case in ("fresh", "recut-member-found", "joined-tip-preferred", "outside-partner", "mixed-fresh", "mixed-edges-moved", "all-at-base", "missing-at-base", "partner-moved", "not-in-set", "unnamed-lone"):
        try:
            cmd_squash(ports, team, args)
        except SystemExit as stopped:
            exit_code = stopped.code
        else:
            exit_code = 0
        assert exit_code == 0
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
