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
from dan.landing.folders import checks, join as joining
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


@pytest.mark.parametrize("case", ["held_partner_moved_after_pass", "held_partner_moved_shared"])
def test_join_carries_pass_past_held_partner_move(tmp_path, monkeypatch, capsys, case):
    if shutil.which(ccwuji_binary(os.path.expanduser)) is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    ports, team, _, _, _, _, _, marker = make_held_set_case(
        tmp_path, monkeypatch, case, Path(__file__).resolve().parents[3] / "bin")
    record = team.dir / "checks/APP.jsonl"
    original = json.loads(record.read_text().splitlines()[0])
    assert original["exit"] == 0
    assert marker.exists()
    marker.unlink()
    capsys.readouterr()

    exit_code = None
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="APP"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code is None
    assert "joined APP" in capsys.readouterr().out
    rows = [json.loads(line) for line in record.read_text().splitlines()]
    assert any(row.get("carried_from") == original["tree"] for row in rows[1:])
    assert not marker.exists()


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


@pytest.mark.parametrize("cwd,wo,paths,exit_code", [
    pytest.param("zone", "APP", [], 0, id="wo-from-zone-folder"),
    pytest.param("web", "APP", [], 0, id="wo-from-other-request-folder"),
    pytest.param("elsewhere", "APP", [], 0, id="wo-from-non-git-folder"),
    pytest.param("elsewhere", "APP", ["app"], 0, id="wo-relative-path-from-elsewhere"),
    pytest.param("zone", None, [], 2, id="no-wo-from-zone-folder"),
])
def test_tool_check_from_anywhere(tmp_path, monkeypatch, cwd, wo, paths, exit_code):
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
    record = team.dir / "checks/APP.jsonl"
    if wo is None:
        assert str(app) not in (record.read_text() if record.exists() else "")
    else:
        assert marker.exists()
        row = json.loads(record.read_text().splitlines()[-1])
        assert row["exit"] == 0
        assert row["folder"] == str(app)


@pytest.mark.parametrize("changed", [
    pytest.param(".github/workflows/release.yml", id="workflow"),
    pytest.param("src/lib.rs", id="rs"),
])
@pytest.mark.parametrize("tao_exit", [0, 4], ids=["clean", "security-only"])
def test_tool_check_runs_cctao_through_codeteam_slot(tmp_path, monkeypatch, changed, tao_exit):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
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
        cmd_tool_check(ports, team, SimpleNamespace(wo="R", paths=[changed]))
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
