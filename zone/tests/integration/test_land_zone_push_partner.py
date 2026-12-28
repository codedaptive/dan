# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.testing import landing_folders
from dan.testing.landing_folders import exit_code, fault_lines, joined, remote_refs


@pytest.fixture
def zone_push_case(tmp_path, monkeypatch):
    return landing_folders.zone_push_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin")


@pytest.mark.parametrize("case", ["partner-pinned", "partner-changed", "zone-moved"])
def test_cmd_zone_push_partner(zone_push_case, tmp_path, capsys, case):
    c = zone_push_case
    tip, retired = joined(c, capsys)
    web = c.repo.parent / "zwt/web"
    c.ports.history.wuji.zone_folder(c.repo, "web", web)
    (web / "web/file").write_text("web work\n")
    c.git(web, "add", "web/file")
    c.git(web, "commit", "-m", "web work")
    partner = c.git(c.repo, "rev-parse", "zone/web")
    origin = c.git(c.repo, "rev-parse", "develop-1.x")
    tree = c.git(c.repo, "merge-tree", "--write-tree", tip, partner)
    merge = c.git(c.repo, "commit-tree", tree, "-p", tip, "-p", partner, "-m", "zit merge")
    c.team.log({"zit": "zone/app", "commit": merge, "tip": tip, "with": {"web": partner},
                "origin": origin, "passed": True})
    if case == "partner-changed":
        (web / "web/file").write_text("changed\n")
        c.git(web, "add", "web/file")
        c.git(web, "commit", "-m", "changed")
    if case == "zone-moved":
        moved_tree = tmp_path / "moved-tree"
        c.git(c.repo, "worktree", "add", "--detach", moved_tree, tip)
        (moved_tree / "web/moved").write_text("outside app\n")
        c.git(moved_tree, "add", "web/moved")
        moved = c.git(c.repo, "commit-tree", c.git(moved_tree, "write-tree"), "-p", tip, "-m", "zone moved")
        c.git(c.repo, "update-ref", "refs/heads/zone/app", moved)
    result = exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app"))
    output = capsys.readouterr().out
    assert not [line for line in output.splitlines() if line.startswith("zone-push app: no remote")]
    if case in ("partner-changed", "zone-moved"):
        assert result == 3
        assert c.tree.exists() and c.team.wo_file("APP").exists() and not retired.exists()
        assert not remote_refs(c)
        assert any(line.startswith("zone-push app: REFUSED") for line in output.splitlines())
        assert "no standing zit pass" in output
        if case == "zone-moved":
            assert f"zone-push app: REFUSED: no standing zit pass on {moved}" in output.splitlines()
        assert not fault_lines(c)
        return
    assert result == 0
    assert "REFUSED" not in output
    assert remote_refs(c)["refs/heads/zone/1.x/app"] == tip
    closed = json.loads(retired.read_text())["closed"]
    assert closed["zit"] == merge
    assert closed.get("kind") == "combined"
    assert closed["with"] == {"web": partner}
    assert not c.team.wo_file("APP").exists()
    assert "closed APP:" in output
    assert closed["joined"] == tip
    assert not c.tree.exists()


@pytest.mark.parametrize("case", ["standalone", "set"])
def test_cmd_zit_pushes_on_pass(zone_push_case, tmp_path, capsys, case):
    from dan.landing.review.records import read_landing_rows

    c = zone_push_case
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    tip = c.git(c.repo, "rev-parse", "zone/app")
    if case == "set":
        web = c.repo.parent / "zwt/web"
        c.ports.history.wuji.zone_folder(c.repo, "web", web)
        web_request = tmp_path / "wo/web/WEB"
        c.ports.history.wuji.request_folder(c.repo, "web", "rwt-WEB", web_request, ("web",))
        (web_request / "web/file").write_text("web work\n")
        c.ports.history.wuji.save(web_request, ("web/file",), "web work")
        c.team.save_wo({"wo": "WEB", "zone": "web", "workspace": "rwt-WEB", "bookmark": "zone/web",
                        "tree": str(web_request), "paths": ["web"]})
        assert tool_check(c.ports, c.team, web_request, "WEB", []) == 0
        assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="WEB")) == 0
        partner = c.git(c.repo, "rev-parse", "zone/web")
        (c.team.dir / SETS_FILE).write_text(json.dumps({"pair": {"named": "2026-12-15", "members": [
            {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]}}))
        tool = tmp_path / "external-bin"
        tool.mkdir()
        runner = tool / "zone-tool"
        runner.write_text('#!/bin/sh\nshift 9\nexec "$@"\n')
        runner.chmod(0o755)
        c.ports.here = tool
        c.team.m["lanes"][0]["test"] = "test -f web/file"
    else:
        c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    assert exit_code(cmd_zit, c.ports, c.team, SimpleNamespace(zone="app")) == 0
    output = capsys.readouterr().out
    if case == "set":
        row = read_landing_rows(c.team, ports=c.ports)[-1]
        assert row["passed"] is True and row["zit"] == "zone/app"
        assert row["tip"] == tip and row["with"] == {"web": partner} and row["commit"] != tip
    assert "zone-push app: pushed" in output
    assert output.index("zit app: PASS") < output.index("zone-push app: pushed")
    assert remote_refs(c)["refs/heads/zone/1.x/app"] == tip
    assert not c.tree.exists()
    closed = json.loads(c.team.wo_file("APP").with_suffix(".retired.json").read_text())["closed"]
    assert closed.get("kind") == ("combined" if case == "set" else "standalone")
    if case == "set":
        assert closed["with"] == {"web": partner}


@pytest.mark.parametrize("zones", [("app",), ("app", "web")], ids=["partial", "last"])
def test_cmd_zone_push_releases_closed_set_members(zone_push_case, tmp_path, zones):
    c = zone_push_case
    c.ports.history.wuji.zone_folder(c.repo, "web", tmp_path / "zwt/web")
    web = tmp_path / "wo/web/WEB"
    c.ports.history.wuji.request_folder(c.repo, "web", "rwt-WEB", web, ("web",))
    (web / "web/file").write_text("web work\n")
    c.ports.history.wuji.save(web, ("web/file",), "web work")
    c.team.save_wo({"wo": "WEB", "zone": "web", "workspace": "rwt-WEB", "bookmark": "zone/web",
                    "tree": str(web), "paths": ["web"]})
    assert tool_check(c.ports, c.team, web, "WEB", []) == 0
    for wo, zone in (("APP", "app"), ("WEB", "web")):
        assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo=wo)) == 0
        tip = c.git(c.repo, "rev-parse", f"zone/{zone}")
        c.team.log({"zit": f"zone/{zone}", "commit": tip, "tip": tip, "passed": True})
    for wo in ("APP", "WEB"):
        rec = c.team.wo(wo)
        rec.update(partners=["partner"], v55_set="pair", merge_parents=["base", "partner"])
        c.team.save_wo(rec)
    sets_path = c.team.dir / SETS_FILE
    sets_path.write_text(json.dumps({"pair": {"named": "first", "members": [
        {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]}}))

    for zone in zones:
        assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone=zone)) == 0

    sets = json.loads(sets_path.read_text())
    if len(zones) == 1:
        members = {member["wo"]: member for member in sets["pair"]["members"]}
        assert members["APP"].get("outcome") == "released"
        assert "outcome" not in members["WEB"]
    else:
        assert "pair" in sets
        assert {member["wo"]: member["outcome"] for member in sets["pair"]["members"]} == {
            "APP": "released", "WEB": "released"}
        assert not (c.team.dir / RETIRED_SETS_DIR / "pair.retired.json").exists()
    for wo in ("APP",) if len(zones) == 1 else ("APP", "WEB"):
        retired = json.loads(c.team.wo_file(wo).with_suffix(".retired.json").read_text())
        assert not {"partners", "v55_set", "merge_parents"} & retired.keys()
