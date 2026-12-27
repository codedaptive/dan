# codechi:test zit
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.moves.advance import move_zones_onto
from dan.testing import landing_folders
from dan.testing.landing_folders import exit_code, fault_lines, joined, remote_refs


@pytest.fixture
def zone_push_case(tmp_path, monkeypatch):
    return landing_folders.zone_push_case(tmp_path, monkeypatch, Path(__file__).resolve().parents[3] / "bin")


@pytest.mark.parametrize("case", ["push", "pushed-by-hand", "refused-retry", "read-back-mismatch", "unreachable",
                                   "no-pass", "failed-zit", "dirty", "extra-commit",
                                   "uncontained-request", "missing-contained", "missing-uncontained",
                                   "partner-pinned", "partner-changed"])
def test_cmd_zone_push(zone_push_case, capsys, monkeypatch, case):
    c = zone_push_case
    tip, retired = joined(c, capsys)
    if case in ("partner-pinned", "partner-changed"):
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
    elif case != "no-pass":
        c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": case != "failed-zit"})
    if case == "unreachable":
        c.remote.rename(c.remote.with_name("away.git"))
    if case in ("uncontained-request", "missing-uncontained"):
        other_tree = c.tree.parent / "OTHER"
        c.ports.history.wuji.request_folder(c.repo, "app", "rwt-OTHER", other_tree, ("app",))
        (other_tree / "app/other").write_text("other work")
        c.ports.history.wuji.save(other_tree, ("app/other",), "other work")
        other = c.git(other_tree, "rev-parse", "HEAD")
        c.team.save_wo({"wo": "OTHER", "zone": "app", "workspace": "rwt-OTHER",
                        "bookmark": "zone/app", "tree": str(other_tree),
                        "joined": "now", "joined_tip": other})
    if case in ("missing-contained", "missing-uncontained"):
        missing_tree = c.tree if case == "missing-contained" else other_tree
        shutil.rmtree(missing_tree)
        assert str(missing_tree) in c.git(c.repo, "worktree", "list", "--porcelain")
    if case == "push":
        (c.repo / ".git/info/exclude").write_text("target/\n.ccting/\nscratch/\n")
        for name in ("target", ".ccting", "scratch"):
            (c.tree / name).mkdir()
            (c.tree / name / "data").write_text("local data")
        (c.tree / ".ccting/ccting.db").write_text("own index")
        ting_log = c.repo.parent / "ting.log"
        listing = json.dumps({"projects": [{"root": str(c.tree)}]})
        for tool in ("ccting", "tingclean"):
            (c.repo.parent / tool).write_text(
                f"#!/bin/sh\nprintf '%s\\n' \"{tool} $*\" >> '{ting_log}'\n"
                f"if [ \"$*\" = \"project list --json\" ]; then printf '%s\\n' '{listing}'; fi\n")
            (c.repo.parent / tool).chmod(0o755)
        monkeypatch.setattr(c.ports, "find_tool", lambda name: (str(c.repo.parent / name), [])
                            if name in ("ccting", "tingclean") else (None, []))
    if case == "pushed-by-hand":
        c.git(c.repo, "push", "backup", f"{tip}:refs/heads/zone/1.x/app")
        (c.remote / "hooks/pre-receive").write_text("#!/bin/sh\nexit 1\n")
        (c.remote / "hooks/pre-receive").chmod(0o755)
    if case == "refused-retry":
        hook = c.remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
    if case == "read-back-mismatch":
        hook = c.remote / "hooks/post-receive"
        hook.write_text('#!/bin/sh\nwhile read old new ref; do git update-ref "$ref" "${new}^"; done\n')
        hook.chmod(0o755)
    if case == "dirty":
        (c.tree / "app/unsaved").write_text("unsaved")
    if case == "extra-commit":
        (c.tree / "app/extra").write_text("extra")
        c.git(c.tree, "add", "app/extra")
        c.git(c.tree, "commit", "-m", "extra")
        extra = c.git(c.tree, "rev-parse", "HEAD")
    args = SimpleNamespace(zone="app")
    result = exit_code(cmd_zone_push, c.ports, c.team, args)
    output = capsys.readouterr().out
    assert not [line for line in output.splitlines() if line.startswith("zone-push app: no remote")]
    if case in ("refused-retry", "read-back-mismatch", "unreachable", "no-pass", "failed-zit", "partner-changed"):
        assert result == (3 if case in ("no-pass", "failed-zit", "partner-changed") else 7)
        assert c.tree.exists() and c.team.wo_file("APP").exists() and not retired.exists()
        if case == "read-back-mismatch":
            assert remote_refs(c) == {"refs/heads/zone/1.x/app": c.git(c.repo, "rev-parse", f"{tip}^")}
        elif case != "unreachable":
            assert not remote_refs(c)
        if case in ("no-pass", "failed-zit", "partner-changed"):
            assert any(line.startswith("zone-push app: REFUSED") for line in output.splitlines())
            if case == "partner-changed":
                assert "no standing zit pass" in output
            assert not fault_lines(c)
            return
        faults = fault_lines(c)
        assert len(faults) == 1
        reason = {"refused-retry": "zone-push-refused ", "read-back-mismatch": "zone-push-read-back ",
                  "unreachable": "zone-push-unreachable "}[case]
        assert faults[0].reason.startswith(reason)
        assert faults[0].tool == ("land" if case == "read-back-mismatch" else "creator")
        assert "backup" in faults[0].reason
        if case == "read-back-mismatch":
            assert faults[0].reason.endswith(f": the remote holds {c.git(c.repo, 'rev-parse', f'{tip}^')}")
            assert faults[0].reason in output
        assert "zone/1.x/app" in faults[0].reason and tip in faults[0].reason
        if case == "unreachable":
            c.remote.with_name("away.git").rename(c.remote)
        else:
            hook.unlink()
        assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
        output = capsys.readouterr().out
    else:
        assert result == (6 if case in ("dirty", "extra-commit") else 0)
        if case == "partner-pinned":
            assert "REFUSED" not in output
            assert remote_refs(c)["refs/heads/zone/1.x/app"] == tip
            closed = json.loads(retired.read_text())["closed"]
            assert closed["zit"] == merge
            assert closed.get("kind") == "combined"
            assert closed["with"] == {"web": partner}
            return
    assert not c.team.wo_file("APP").exists()
    record = json.loads(retired.read_text())
    assert record["closed"]["joined"] == tip
    assert record["closed"]["zit"] == tip
    assert "closed APP:" in output
    if case in ("uncontained-request", "missing-uncontained"):
        assert other_tree.exists() == (case == "uncontained-request")
        assert c.team.wo_file("OTHER").exists()
        assert not c.team.wo_file("OTHER").with_suffix(".retired.json").exists()
    if case == "missing-uncontained":
        faults = fault_lines(c)
        assert len(faults) == 1
        assert faults[0].reason.startswith("zone-push-") and "OTHER" in faults[0].reason
        assert faults[0].tool == "coord-app"
    assert remote_refs(c)["refs/heads/zone/1.x/app"] == tip
    assert record["closed"] == {"joined": tip, "zit": tip, "kind": "standalone", "remote": "backup",
                                "branch": "zone/1.x/app", "pushed": tip, "read_back": tip,
                                **({"folder": "already removed"} if case == "missing-contained" else {})}
    assert f"zone-push app: pushed {tip} to backup zone/1.x/app" in output
    if case in ("dirty", "extra-commit"):
        assert c.tree.exists() and "removed_by" not in record
        assert "kept APP:" in output and "folder-remove APP removes it" in output
        assert len(fault_lines(c)) == 1
        if case == "dirty":
            assert (c.tree / "app/unsaved").read_text() == "unsaved"
        else:
            assert c.git(c.tree, "rev-parse", "HEAD") == extra
            assert exit_code(cmd_folder_remove, c.ports, c.team,
                             SimpleNamespace(wo="APP", force=True, drop=True, reason="discard extra")) == 0
            assert not c.tree.exists()
    else:
        assert record["removed_by"] == "zone-push"
        assert not c.tree.exists()
        assert str(c.tree) not in c.git(c.repo, "worktree", "list", "--porcelain")
        assert not c.git(c.repo, "for-each-ref", "refs/heads/req/app/rwt-APP")
        if case == "push":
            kept = c.git(c.repo, "for-each-ref", "--format=%(objectname)", "refs/wuji/dropped/app/rwt-APP/")
            assert tip in kept.splitlines()
            calls = ting_log.read_text().splitlines()
            assert f"ccting project remove {c.tree}" in calls
            assert not [call for call in calls if "uninit" in call or call.startswith("tingclean")]


def test_cmd_zone_push_replayed_tip(zone_push_case):
    c = zone_push_case
    args = SimpleNamespace(zone="app")
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    original = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": original, "tip": original, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    other_tree = c.tree.parent / "OTHER"
    c.ports.history.wuji.request_folder(c.repo, "app", "rwt-OTHER", other_tree, ("app",))
    (other_tree / "app/other").write_text("other work\n")
    c.ports.history.wuji.save(other_tree, ("app/other",), "other work")
    c.team.save_wo({"wo": "OTHER", "zone": "app", "workspace": "rwt-OTHER", "bookmark": "zone/app",
                    "tree": str(other_tree), "paths": ["app"]})
    assert tool_check(c.ports, c.team, other_tree, "OTHER", []) == 0
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="OTHER")) == 0
    other = c.git(c.repo, "rev-parse", "zone/app")
    assert other == c.git(other_tree, "rev-parse", "HEAD")
    base = c.git(c.repo, "rev-parse", "develop-1.x")
    tree = c.git(c.repo, "rev-parse", original + "^{tree}")
    other_content = c.git(c.repo, "rev-parse", other + "^{tree}")
    new_base = c.git(c.repo, "commit-tree", tree, "-p", base, "-m", "new develop")
    c.git(c.repo, "update-ref", "refs/heads/develop-1.x", new_base)
    replay1 = c.git(c.repo, "commit-tree", tree, "-p", new_base, "-m", "replayed zone")
    replay2 = c.git(c.repo, "commit-tree", other_content, "-p", replay1, "-m", "replayed other")
    c.git(c.repo, "update-ref", "refs/heads/zone/app", replay2)
    c.git(c.repo, "update-ref", f"refs/wuji/replayed/app/{other}", replay2)
    c.team.log({"zit": "zone/app", "commit": replay2, "tip": replay2, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    branch = "refs/heads/zone-replay/1.x/app/" + new_base[:12]
    assert remote_refs(c) == {"refs/heads/zone/1.x/app": original, branch: replay2}
    assert not c.team.wo_file("OTHER").exists()
    retired = json.loads(c.team.wo_file("OTHER").with_suffix(".retired.json").read_text())
    assert retired["closed"]["branch"] == branch.removeprefix("refs/heads/")
    assert retired["removed_by"] == "zone-push"
    assert not other_tree.exists()
    later = c.git(c.repo, "commit-tree", other_content, "-p", replay2, "-m", "later zone work")
    c.git(c.repo, "update-ref", "refs/heads/zone/app", later)
    c.team.log({"zit": "zone/app", "commit": later, "tip": later, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    assert remote_refs(c) == {"refs/heads/zone/1.x/app": original, branch: later}
    newer_base = c.git(c.repo, "commit-tree", tree, "-p", new_base, "-m", "newer develop")
    c.git(c.repo, "update-ref", "refs/heads/develop-1.x", newer_base)
    later_tree = c.git(c.repo, "rev-parse", later + "^{tree}")
    newer_tip = c.git(c.repo, "commit-tree", later_tree, "-p", newer_base, "-m", "replayed later zone work")
    c.git(c.repo, "update-ref", "refs/heads/zone/app", newer_tip)
    c.team.log({"zit": "zone/app", "commit": newer_tip, "tip": newer_tip, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    assert remote_refs(c) == {"refs/heads/zone/1.x/app": original, branch: later,
                              "refs/heads/zone-replay/1.x/app/" + newer_base[:12]: newer_tip}
    rebuilt = c.git(c.repo, "commit-tree", later_tree, "-p", newer_base, "-m", "rebuilt zone work")
    c.git(c.repo, "update-ref", "refs/heads/zone/app", rebuilt)
    c.team.log({"zit": "zone/app", "commit": rebuilt, "tip": rebuilt, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    assert remote_refs(c) == {"refs/heads/zone/1.x/app": original, branch: later,
                              "refs/heads/zone-replay/1.x/app/" + newer_base[:12]: newer_tip,
                              "refs/heads/zone-replay/1.x/app/" + newer_base[:12] + "-" + rebuilt[:12]: rebuilt}


def test_cmd_zone_push_after_move(zone_push_case):
    c = zone_push_case
    args = SimpleNamespace(zone="app")
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    original = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": original, "tip": original, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    old_base = c.git(c.repo, "rev-parse", "develop-1.x")
    develop_tree = c.repo.parent / "develop-work"
    c.git(c.repo, "worktree", "add", "--detach", develop_tree, old_base)
    (develop_tree / "web/next").write_text("new base work\n")
    c.git(develop_tree, "add", "web/next")
    tree = c.git(develop_tree, "write-tree")
    commit = c.git(c.repo, "commit-tree", tree, "-p", old_base, "-m", "new develop")
    c.git(c.repo, "update-ref", "refs/heads/develop-1.x", commit)
    new_base = c.git(c.repo, "rev-parse", "develop-1.x")
    assert move_zones_onto(c.ports, c.team, "develop-1.x", ["app"])["app"] == "moved"
    moved_tip = c.git(c.repo, "rev-parse", "zone/app")
    assert moved_tip != original
    assert c.git(c.repo, "merge-base", "--is-ancestor", new_base, "zone/app") == ""
    c.team.log({"zit": "zone/app", "commit": moved_tip, "tip": moved_tip, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    refs = remote_refs(c)
    assert refs == {"refs/heads/zone/1.x/app": original,
                    "refs/heads/zone-replay/1.x/app/" + new_base[:12]: moved_tip}
    assert "refs/heads/zone-replay/1.x/app/" + old_base[:12] not in refs


def test_cmd_zone_push_closes_after_move(zone_push_case, capsys):
    c = zone_push_case
    args = SimpleNamespace(zone="app")
    (c.tree / "app/lines").write_text("one\ntwo\nthree\n")
    c.ports.history.wuji.save(c.tree, ("app/lines",), "add lines")
    assert tool_check(c.ports, c.team, c.tree, "APP", []) == 0
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    original = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": original, "tip": original, "passed": True})
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    develop_tree = c.repo.parent / "develop-work"
    c.git(c.repo, "worktree", "add", "--detach", develop_tree, original)
    (develop_tree / "app/lines").write_text("one\ntwo\nchanged three\n")
    c.git(develop_tree, "add", "app/lines")
    tree = c.git(develop_tree, "write-tree")
    commit = c.git(c.repo, "commit-tree", tree, "-p", original, "-m", "new develop")
    c.git(c.repo, "update-ref", "refs/heads/develop-1.x", commit)
    other_tree = c.tree.parent / "OTHER"
    c.ports.history.wuji.request_folder(c.repo, "app", "rwt-OTHER", other_tree, ("app",))
    (other_tree / "app/lines").write_text("changed one\ntwo\nthree\n")
    c.ports.history.wuji.save(other_tree, ("app/lines",), "change first line")
    c.team.save_wo({"wo": "OTHER", "zone": "app", "workspace": "rwt-OTHER", "bookmark": "zone/app",
                    "tree": str(other_tree), "paths": ["app"]})
    assert tool_check(c.ports, c.team, other_tree, "OTHER", []) == 0
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="OTHER")) == 0
    assert move_zones_onto(c.ports, c.team, "develop-1.x", ["app"])["app"] == "moved"
    moved_tip = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": moved_tip, "tip": moved_tip, "passed": True})
    capsys.readouterr()
    assert exit_code(cmd_zone_push, c.ports, c.team, args) == 0
    assert any(line.startswith("closed OTHER: ") for line in capsys.readouterr().out.splitlines())
    retired = json.loads(c.team.wo_file("OTHER").with_suffix(".retired.json").read_text())
    assert retired["removed_by"] == "zone-push"
    assert not other_tree.exists()


def test_cmd_zone_push_keeps_common_fork(zone_push_case, capsys):
    c = zone_push_case
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    tip = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    base = c.git(c.repo, "rev-parse", "develop-1.x")
    tree = c.git(c.repo, "rev-parse", "develop-1.x^{tree}")
    fork = c.git(c.repo, "commit-tree", tree, "-p", base, "-m", "fork")
    boundary = c.git(c.repo, "commit-tree", tree, "-p", fork, "-m", "boundary")
    other_tree = c.tree.parent / "OTHER"
    other_tree.mkdir()
    c.team.save_wo({"wo": "OTHER", "zone": "app", "workspace": "rwt-OTHER", "bookmark": "zone/app",
                    "tree": str(other_tree), "joined": "now", "joined_tip": fork, "zone_boundary": boundary})
    capsys.readouterr()
    assert exit_code(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone="app")) == 0
    assert not any(line.startswith("closed OTHER") for line in capsys.readouterr().out.splitlines())
    assert c.team.wo_file("OTHER").exists()
    assert not c.team.wo_file("OTHER").with_suffix(".retired.json").exists()


@pytest.mark.parametrize("case", ["standalone", "set"])
def test_cmd_zit_pushes_on_pass(zone_push_case, capsys, monkeypatch, case):
    from dan.landing.folders import validation
    from dan.landing.review.records import read_landing_rows

    c = zone_push_case
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    tip = c.git(c.repo, "rev-parse", "zone/app")
    if case == "set":
        web = c.repo.parent / "zwt/web"
        c.ports.history.wuji.zone_folder(c.repo, "web", web)
        (web / "web/file").write_text("web work\n")
        c.git(web, "add", "web/file")
        c.git(web, "commit", "-m", "web work")
        partner = c.git(c.repo, "rev-parse", "zone/web")
        (c.team.dir / SETS_FILE).write_text(json.dumps({"pair": {"named": "2026-12-15", "members": [
            {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]}}))
        monkeypatch.setattr(validation, "zit_passes", lambda *args, **kwargs: True)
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
