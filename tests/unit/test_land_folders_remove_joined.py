# codechi:test zit
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import join
from dan.landing.folders import join_save
from dan.landing.folders import retirement as folders_retirement
from dan.landing.folders import reviews as folders_reviews
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate

WARNING = "sync failed\npermission denied"


class TestJoinRemoval:
    @pytest.mark.parametrize(
        "name,status,warning,entries,expected_exit,expected_err,has_finding",
        [
            ("join-warning", "joined", WARNING, (), 4,
             ["join-warning: zone folder sync failed: sync failed; permission denied"], False),
            ("join-clean", "joined", None, (), None, [], False),
            ("move-warning", "moved", WARNING, (), 3,
             ["move-warning: zone folder sync failed: sync failed; permission denied"], False),
            ("join-build", "joined", None, ("cargo-target", "DerivedData", ".build"), None, [], False),
            ("join-finding", "joined", None, (), None, [], True),
            ("move-finding", "moved", None, (), 3, [], True),
        ],
        ids=["join-warning", "join-clean", "move-warning", "join-build", "join-finding", "move-finding"],
    )
    def test_join_keeps_folder(self, monkeypatch, capsys, name, status, warning, entries,
                               expected_exit, expected_err, has_finding):
        finding = {"kind": "security", "where": "app.py:12", "severity": "high", "owner": "app", "text": "unsafe input"}
        findings = [finding] if has_finding else []
        ports = folder_case(now=lambda: "fixed-time", zone_set=lambda *args: None,
                            security_findings=lambda tree: findings,
                            zone_tool=lambda: SimpleNamespace(review_findings=lambda tree: findings))
        ports.proc.programs["make"] = Mock(return_value=(0, Result(0)))
        ports.here = Path("/repo/bin")
        ports.files.ensure_folder("/repo/zone")
        ports.files.write_text("/repo/zone/zone.mk", "zone-clean:\n")
        team = RequestTeam(ports)
        team.m["land"] = {"enabled": True}
        tree = team.root / "wo" / "app" / name
        ports.files.ensure_folder(tree)
        for entry in entries:
            ports.files.ensure_folder(tree / entry)
            ports.files.write_text(tree / entry / "output", "build output")
        team.save_wo({"wo": name, "zone": "app", "tree": str(tree), "workspace": name, "bookmark": "zone/app"})
        monkeypatch.setattr(join, "require_tool_check", Mock(return_value={"tree": "tree", "own_diff": "a" * 64, "exit": 0}))
        monkeypatch.setattr(join, "carry_tool_check", Mock(return_value=None))
        ports.request_partners = Mock(return_value=[])
        ports.git = Mock(return_value=SimpleNamespace(stdout="boundary\n"))
        ports.proc.programs["git"] = lambda inv: (0, Result(0, str(tree).encode() if "--show-toplevel" in inv.argv else b""))
        ports.join_base = Mock(return_value={})
        ports.not_joined = Mock(return_value=False)
        ports.history.zit_lock = Mock(return_value=nullcontext())
        ports.history.join = Mock(return_value=SimpleNamespace(status=status, conflicts={}, warning=warning))

        ports.history.remove_folder = Mock(side_effect=lambda repo, workspace: ports.files.remove_tree(tree))
        exit_code = None
        try:
            join.cmd_join(ports, team, SimpleNamespace(wo=name))
        except SystemExit as exc:
            exit_code = exc.code
        output = capsys.readouterr()
        assert exit_code == expected_exit
        assert sorted(output.err.splitlines()) == sorted(expected_err)
        ports.history.remove_folder.assert_not_called()
        ports.proc.programs["make"].assert_not_called()
        assert ports.files.exists(tree)
        for entry in entries:
            assert ports.files.read_text(tree / entry / "output") == "build output"
        live = team.wo_file(name)
        assert ports.files.exists(live)
        assert not ports.files.exists(live.with_suffix(".retired.json"))
        if status == "joined":
            assert team.wo(name)["joined"] == "fixed-time"
            assert f"joined {name}: zone/app" in output.out.splitlines()
        else:
            assert "joined" not in team.wo(name)
        if has_finding:
            held = team.dir / "security-held" / "app.jsonl"
            if status == "joined":
                assert ports.files.exists(held)
                records = [json.loads(line) for line in ports.files.read_text(held).splitlines()]
                assert len(records) == 1
                assert {key: records[0][key] for key in ("where", "severity", "owner", "text")} == {
                    "where": "app.py:12", "severity": "high", "owner": "app", "text": "unsafe input"
                }
                assert "findings_held" in team.wo(name)
                assert len(team.notifications) == 1
                assert team.notifications[0][1] == "NOTE"
                assert "app.py:12" in team.notifications[0][2]
            else:
                assert not ports.files.exists(held)
                assert not team.notifications


def test_remove_joined_holds_and_raises_only_new_findings(tmp_path, monkeypatch):
    import os
    import shutil
    import subprocess

    from dan.landing.folders.remove import remove_request_tree
    from dan.program.landing import open_landing
    from dan.program.wujiflow import workflow

    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.fail("This test needs the real ccwuji on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/file").write_text("base\n")
    git(repo, "add", "app")
    git(repo, "commit", "-m", "base")
    remote = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\njin = 2\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[2] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    ports.proc.spawn_detached = Mock()
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"]})
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    tree = tmp_path / "wo/app/rwt-R"
    ports.history.wuji.request_folder(repo, "app", "rwt-R", tree, ("app",))
    findings = [{"kind": "security", "where": "app/one.py:1", "text": "first", "severity": "high"},
                {"kind": "security", "where": "app/two.py:2", "text": "second", "severity": "high"}]
    guard = Path(git(tree, "rev-parse", "--absolute-git-dir")) / "codeteam-test-guards.json"
    guard.write_text(json.dumps({"reviews": [{"findings": findings}]}))
    rec = {"wo": "R", "zone": "app", "workspace": "rwt-R", "tree": str(tree), "joined": "earlier",
           "findings_held": [["app/one.py:1", "first"]]}
    team.save_wo(rec)
    held = team.dir / "security-held/app.jsonl"
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text(json.dumps(findings[0]) + "\n")

    remove_request_tree(ports, team, rec)

    assert [(row["where"], row["text"]) for row in map(json.loads, held.read_text().splitlines())] == [
        ("app/one.py:1", "first"), ("app/two.py:2", "second")]
    assert ports.proc.spawn_detached.call_count == 1
    notice = ports.proc.spawn_detached.call_args.args[0][2]
    assert " NOTE Orchestrator " in notice and "app/two.py:2: second" in notice
    assert not tree.exists()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, join, 'git')
    isolate(monkeypatch, join_save, 'now')
    isolate(monkeypatch, folders_retirement, 'now')
    isolate(monkeypatch, folders_reviews, 'hold_security_findings', 'now', 'security_findings')
