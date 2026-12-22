# codechi:test zit
import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.checks.command import cmd_tool_check
from dan.landing.folders import checks, join as joining
from dan.paths.wuji import ccwuji_binary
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


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, checks, 'git')
