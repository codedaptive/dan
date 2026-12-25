# codechi:test zit
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.checks.command import cmd_tool_check
from dan.landing.checks.composition_id import composition_id
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.folders import checks, join as joining
from dan.paths.env_prefix import env_prefix
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("rows,ccjin,expected,output", [
    pytest.param([], False, None, ("T1", "no record for this tree", "no passing tool-check", "tool-check --wo w"),
                 id="no-record"),
    pytest.param([{"tree": "T0", "exit": 0, "folder": "/elsewhere/folder"}], False, None,
                 ("T1", "no record for this tree", "T0", "/elsewhere/folder", "tool-check --wo w"), id="other-tree"),
    pytest.param([{"tree": "T1", "exit": 0}, {"tree": "T1", "exit": 1}], False, None,
                 ("T1", "exit 1", "tool-check --wo w"), id="newest-fails"),
    pytest.param([{"tree": "T1", "exit": 0}], False, {"tree": "T1", "exit": 0}, (), id="passing"),
    pytest.param([{"tree": "T1", "exit": 1}, {"tree": "T1", "exit": 0}], False,
                 {"tree": "T1", "exit": 0}, (), id="newest-passes"),
    pytest.param([{"tree": "T0", "exit": 0}], True, None, ("tool-check --wo w",), id="receipts-apart"),
    pytest.param([{"tree": "T0", "exit": 0}], False, None, ("tool-check --wo w",), id="receipts-apart-no-ccjin"),
    pytest.param([{"tree": "T1", "exit": 0},
                  {"tree": "T1", "exit": 5, "mode": "compare", "did_not_build": ["cjin-discovery"]}],
                 False, None, ("T1", "exit 5", "cjin-discovery", "tool fault"), id="newest-tool-fault"),
])
def test_require_tool_check(tmp_path, monkeypatch, capsys, rows, ccjin, expected, output):
    ports = folder_case(tmp_path)
    team = RequestTeam(ports, tmp_path)
    team.m = {"land": {"root_files": ["jin.toml"] if ccjin else []}}
    team.manifest = tmp_path / "team.toml"
    if rows:
        ports.files.ensure_folder(team.dir / "checks")
        ports.files.write(team.dir / "checks/w.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
    ports.git = lambda folder, *args, **kwargs: SimpleNamespace(
        stdout="T1\n", returncode=0 if args == (
            "diff", "--quiet", "T0", "T1", "--", ".", ":(exclude)validation/jin") else 1)

    if expected is None:
        with pytest.raises(SystemExit) as exc:
            checks.require_tool_check(ports, team, {"wo": "w", "tree": str(tmp_path)})
        assert exc.value.code == 3
        text = capsys.readouterr().out
        assert all(token in text for token in output)
    else:
        assert checks.require_tool_check(ports, team, {"wo": "w", "tree": str(tmp_path)}) == expected


@pytest.fixture
def set_check_row():
    def plant(team, app, commit, tree, pins, patches, own_patch, composed_tree, exit_code):
        row = {
            "set": "pair", "pins": sorted(pins), "patches": sorted(patches), "own_patch": own_patch,
            "composed_tree": composed_tree, "composition": composition_id(patches, composed_tree),
            "pin": f"app:APP@{commit}", "commit": commit, "tree": tree,
            "folder": str(app), "exit": exit_code, "mode": "set", "findings": [],
        }
        (team.dir / "checks").mkdir(exist_ok=True)
        (team.dir / "checks/APP.jsonl").write_text(json.dumps(row) + "\n")
        return row
    return plant


@pytest.mark.parametrize("case,output", [
    pytest.param("set-row-current", (), id="set-row-current"),
    pytest.param("member-tree-changed", ("app:APP", "own patch", "tool-check --set", "pair"), id="member-tree-changed"),
    pytest.param("base-tree-changed", ("composed tree", "tool-check --set", "pair"), id="base-tree-changed"),
    pytest.param("no-tree-key", ("patches", "tool-check --set", "pair"), id="no-tree-key"),
    pytest.param("own-folder-row-only", ("tool-check --set",), id="own-folder-row-only"),
    pytest.param("failing-set-row", ("exit 2",), id="failing-set-row"),
    pytest.param("partner-hash-moved-trees-same", (), id="partner-hash-moved-trees-same"),
    pytest.param("joined-partner-plain", (), id="joined-partner-plain"),
])
def test_require_tool_check_set_source(tmp_path, monkeypatch, capsys, set_check_row, case, output):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)

    def git(folder, *args):
        return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()

    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "commit", "--allow-empty", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    app, web = tmp_path / "app", tmp_path / "web"
    for folder, branch, name in ((app, "req/app/rwt-APP", "app"), (web, "req/web/rwt-WEB", "web")):
        git(repo, "worktree", "add", "-b", branch, str(folder), base)
        (folder / name).write_text(name + " work\n")
        git(folder, "add", name)
        git(folder, "commit", "-m", name)
    web_commit = git(web, "rev-parse", "HEAD")
    git(app, "merge", "--no-ff", "--no-edit", web_commit)
    app_commit = git(app, "rev-parse", "HEAD")
    app_tree = git(app, "rev-parse", "HEAD^{tree}")
    composed_tree = app_tree
    git(repo, "branch", "zone/web", web_commit)

    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n[land]\nenabled = true\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    members = [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]
    (team.dir / "v55-sets.json").write_text(json.dumps({"pair": {"named": "today", "members": members}}))
    rec = {"wo": "APP", "zone": "app", "workspace": "rwt-APP", "tree": str(app)}
    partner = {"wo": "WEB", "zone": "web", "workspace": "rwt-WEB", "tree": str(web)}
    team.save_wo(rec)
    team.save_wo(partner)
    monkeypatch.setattr(ports, "request_partners", lambda team, zone, wo: ["partner"])
    monkeypatch.setattr(ports, "wuji_base", lambda tree: base)
    app_patch = own_patch_hash(ports, team, app, tool_check_base(ports, team, app))
    web_patch = own_patch_hash(ports, team, web, tool_check_base(ports, team, web))
    row = set_check_row(team, app, app_commit, app_tree,
                        [f"app:APP@{app_commit}", f"web:WEB@{web_commit}"],
                        [f"app:APP@{app_patch}", f"web:WEB@{web_patch}"], app_patch,
                        composed_tree, 2 if case == "failing-set-row" else 0)
    if case == "own-folder-row-only":
        (team.dir / "checks/APP.jsonl").write_text(json.dumps({"tree": app_tree, "exit": 0}) + "\n")
    if case == "no-tree-key":
        del row["patches"]
        (team.dir / "checks/APP.jsonl").write_text(json.dumps(row) + "\n")
    if case == "member-tree-changed":
        (app / "app").write_text("changed app work\n")
        git(app, "add", "app")
        git(app, "commit", "-m", "app moved")
    if case == "base-tree-changed":
        (repo / "base-file").write_text("new base content\n")
        git(repo, "add", "base-file")
        git(repo, "commit", "-m", "base moved")
        base = git(repo, "rev-parse", "HEAD")
        git(app, "merge", "--no-ff", "--no-edit", base)
        assert own_patch_hash(ports, team, app, tool_check_base(ports, team, app)) == app_patch
    if case in ("partner-hash-moved-trees-same", "joined-partner-plain"):
        partner["joined"] = "today"
        team.save_wo(partner)
        if case == "partner-hash-moved-trees-same":
            moved = git(repo, "commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "zone moved")
            replay = git(repo, "commit-tree", f"{web_commit}^{{tree}}", "-p", moved, "-m", "web replayed")
            git(repo, "update-ref", "refs/heads/zone/web", replay)

    if output:
        with pytest.raises(SystemExit) as exc:
            checks.require_tool_check(ports, team, rec)
        assert exc.value.code == 3
        text = capsys.readouterr().out
        assert all(token in text for token in output)
    else:
        assert checks.require_tool_check(ports, team, rec) == row


def test_join_refuses_pass_after_own_change_and_partner_move(tmp_path, monkeypatch, capsys):
    if shutil.which(ccwuji_binary(os.path.expanduser)) is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    ports, team, git, _, app, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "held_partner_moved_after_pass", Path(__file__).resolve().parents[3] / "bin")
    (app / "app/file").write_text("changed own work\n")
    git(app, "add", "app/file")
    git(app, "commit", "--amend", "--no-edit")
    (web / "web/file").write_text("web updated after own change\n")
    ports.history.wuji.save(web, ("web/file",), "more web work after own change")
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        joining.cmd_join(ports, team, SimpleNamespace(wo="APP"))
    assert exc.value.code == 3
    assert "tool-check not carried" in capsys.readouterr().out
    record = team.dir / "checks/APP.jsonl"
    assert not any(json.loads(line).get("carried_from") for line in record.read_text().splitlines())


def test_join_refuses_pass_from_before_in_reach_partner_move(tmp_path, monkeypatch, capsys):
    if shutil.which(ccwuji_binary(os.path.expanduser)) is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    ports, team, _, _, _, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "held_partner_moved_in_reach_then_out", Path(__file__).resolve().parents[3] / "bin")
    record = team.dir / "checks/APP.jsonl"
    original = json.loads(record.read_text().splitlines()[0])
    with pytest.raises(SystemExit) as first:
        joining.cmd_join(ports, team, SimpleNamespace(wo="APP"))
    assert first.value.code == 3
    (web / "web/file").write_text("web updated again\n")
    ports.history.wuji.save(web, ("web/file",), "more web work")
    capsys.readouterr()
    with pytest.raises(SystemExit) as second:
        joining.cmd_join(ports, team, SimpleNamespace(wo="APP"))
    assert second.value.code == 3
    output = capsys.readouterr().out
    assert "tool-check not carried" in output
    assert "joined APP" not in output
    assert not any(json.loads(line).get("carried_from") == original["tree"] for line in record.read_text().splitlines())


@pytest.mark.parametrize("cwd,wo,paths,exit_code,recorded", [
    pytest.param("zone", "APP", [], 0, True, id="wo-from-zone-folder"),
    pytest.param("web", "APP", [], 0, True, id="wo-from-other-request-folder"),
    pytest.param("elsewhere", "APP", [], 0, True, id="wo-from-non-git-folder"),
    pytest.param("elsewhere", "APP", ["app"], 0, True, id="wo-relative-path-from-elsewhere"),
    pytest.param("elsewhere", "APP", ["web"], 0, False, id="wo-non-covering-relative-path-from-elsewhere"),
    pytest.param("zone", None, [], 2, False, id="no-wo-from-zone-folder"),
])
def test_tool_check_from_anywhere(tmp_path, monkeypatch, cwd, wo, paths, exit_code, recorded):
    if shutil.which(ccwuji_binary(os.path.expanduser)) is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    ports, team, _, _, app, web, _, marker = make_held_set_case(
        tmp_path, monkeypatch, "held", Path(__file__).resolve().parents[3] / "bin")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir({"zone": tmp_path / "zwt/app", "web": web, "elsewhere": elsewhere}[cwd])
    with pytest.raises(SystemExit) as exc:
        cmd_tool_check(ports, team, SimpleNamespace(wo=wo, paths=paths))
    assert exc.value.code == exit_code
    assert marker.exists()
    record = team.dir / "checks/APP.jsonl"
    if not recorded:
        assert str(app) not in (record.read_text() if record.exists() else "")
    else:
        row = json.loads(record.read_text().splitlines()[-1])
        assert row["exit"] == 0
        assert row["folder"] == str(app)


@pytest.mark.parametrize("changed", [
    pytest.param(".github/workflows/release.yml", id="own-diff-workflow-only"),
    pytest.param("src/lib.rs", id="own-diff-rs"),
])
@pytest.mark.parametrize("tao_exit", [0, 4], ids=["clean", "security-only"])
def test_tool_check_uses_own_diff_paths(tmp_path, monkeypatch, changed, tao_exit):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    top = tmp_path / "request"
    top.mkdir()
    (top / "src").mkdir()
    (top / "src/lib.rs").write_text("pub fn base() {}\n")
    (top / "Cargo.toml").write_text('[package]\nname = "example"\nversion = "0.1.0"\n')
    (top / "tao.toml").write_text("")
    for args in (("init", "-b", "main"), ("add", "."), ("commit", "-m", "base")):
        subprocess.run(["git", *args], cwd=top, check=True, capture_output=True, text=True)
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=top, check=True, capture_output=True, text=True).stdout.strip()
    (top / changed).parent.mkdir(parents=True, exist_ok=True)
    (top / changed).write_text("request change\n")
    for args in (("add", "."), ("commit", "-m", "request")):
        subprocess.run(["git", *args], cwd=top, check=True, capture_output=True, text=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{top}"\nworktree_root = "{tmp_path}"\nbase = "main"\n[land]\nenabled = true\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    rec = {"wo": "R", "tree": str(top), "zone_boundary": base}
    team.save_wo(rec)
    argv_file = tmp_path / "slot-argv.json"
    cctao = tmp_path / "cctao"
    cctao.write_text(f'#!{sys.executable}\nimport json, sys\n'
                     f'print(json.dumps({{"exit": {tao_exit}, "findings": []}}))\n'
                     f'sys.exit({tao_exit})\n')
    cctao.chmod(0o755)
    slot = tmp_path / "codeteam-slot"
    slot.write_text(f'#!{sys.executable}\nimport json, subprocess, sys\n'
                    f'with open({str(argv_file)!r}, "w") as f: json.dump(sys.argv[1:], f)\n'
                    f'run = subprocess.run([{str(cctao)!r}, *sys.argv[2:]], capture_output=True, text=True)\n'
                    'sys.stdout.write(run.stdout)\nsys.stderr.write(run.stderr)\nsys.exit(run.returncode)\n')
    slot.chmod(0o755)
    monkeypatch.setattr(ports, "find_tool", lambda name: (str(slot) if name == "codeteam-slot" else None,
                                                        ("PATH", "home")))
    with pytest.raises(SystemExit) as exc:
        cmd_tool_check(ports, team, SimpleNamespace(wo="R", paths=[]))
    assert exc.value.code == 0
    row = checks.require_tool_check(ports, team, rec)
    assert row["exit"] == 0
    assert row["folder"] == str(top)
    argv = json.loads(argv_file.read_text())
    assert argv[:2] == ["cctao", "check"]
    assert argv[7:] == [changed]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, checks, 'git')
