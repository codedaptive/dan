# codechi:test zit
import json
import sys
from io import StringIO
from unittest.mock import Mock

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.session import CheckPorts, ManifestPorts
from dan.runtime.check_manifests import main
from dan.runtime.check_team.setup import check
from dan.runtime.continue_tool import owner_refused, teams


def write_manifest(files, path, product, v55, root):
    text = (f'product = {json.dumps(product)}\nrepo = {json.dumps(str(root / "repo"))}\n'
            f'base = "main"\nworktree_root = {json.dumps(str(root))}\n'
            '[land]\nenabled = true\n')
    if v55 is not None:
        text += f'v55 = {json.dumps(v55)}\n'
    files.ensure_folder(path.parent)
    files.write_text(path, text)


@pytest.mark.parametrize("v55,refused", [(False, True), (1, True), ("true", True), (None, False), (True, False)],
                         ids=["false", "one", "string-true", "absent", "true"])
def test_team_load(runtime_session, shared_files, tmp_path, capsys, v55, refused):
    manifest = tmp_path / "a.toml"
    write_manifest(shared_files, manifest, "a", v55, tmp_path)
    if refused:
        with pytest.raises(SystemExit) as exc:
            runtime_session.Team(manifest)
        assert exc.value.code == 5
        assert capsys.readouterr().err == "v5.4 landing no longer exists; remove v55 = false\n"
    else:
        assert runtime_session.Team(manifest).product == "a"
        assert capsys.readouterr().err == ""
    log = runtime_session.home() / ".local/state/code-chi/tool-faults.log"
    lines = list(shared_files.lines(log)) if shared_files.exists(log) else []
    if refused:
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert (fault.tool, fault.reason, fault.folder) == ("ccdan", "v54-refused", str(shared_files.resolve(manifest)))
    else:
        assert lines == []


def test_check_manifests(shared_files, tmp_path, capsys):
    manifest = tmp_path / "teams" / "a.toml"
    write_manifest(shared_files, manifest, "a", False, tmp_path)
    ports = ManifestPorts(stdout=lambda: sys.stdout, files=shared_files, here=tmp_path / "bin",
                          session_team=Mock(), landing_team=Mock(),
                          history_problem=Mock(return_value=None))
    assert main(ports, []) == 1
    assert "FAIL a.toml (ccdan): v5.4 landing no longer exists; remove v55 = false" in capsys.readouterr().out.splitlines()
    ports.session_team.assert_not_called()
    ports.landing_team.assert_not_called()


def test_plan_check(runtime_session, shared_files, tmp_path, capsys):
    manifest = tmp_path / "a.toml"
    write_manifest(shared_files, manifest, "a", False, tmp_path)
    runtime_session.ports.land_module = Mock()
    args = runtime_session.parse(None, ["plan-check", str(manifest), "wo1"])
    with pytest.raises(SystemExit) as exc:
        runtime_session.main(args)
    assert exc.value.code == 5
    assert capsys.readouterr().err == "v5.4 landing no longer exists; remove v55 = false\n"
    runtime_session.ports.land_module.assert_not_called()


def test_continue_refused(runtime_session, shared_files, tmp_path):
    ports = runtime_session.ports
    ports.home, ports.log = tmp_path, tmp_path / "continue.log"
    write_manifest(shared_files, tmp_path / "teams" / "a.toml", "a", False, tmp_path / "a")
    write_manifest(shared_files, tmp_path / "teams" / "b.toml", "b", True, tmp_path / "b")
    ports.open_team = Mock()
    assert teams(ports) == {"b": tmp_path / "b" / "team"}
    assert owner_refused(ports, None, "a", "cli") == "unknown owner: ?"
    ports.open_team.assert_not_called()


@pytest.mark.parametrize("v55", [False, True], ids=["refused", "allowed"])
def test_seat_of(runtime_session, shared_files, tmp_path, v55):
    runtime_session.ports.env["CODETEAM_HOME"] = str(tmp_path)
    root = tmp_path / "worktree"
    write_manifest(shared_files, tmp_path / "teams" / "a.toml", "a", v55, root)
    state = root / "team" / "v2" / "state.json"
    shared_files.ensure_folder(state.parent)
    shared_files.write_text(state, json.dumps({"cli": {"sid": "S1"}}))
    seat = runtime_session.seat_of("S1")
    if v55:
        assert seat is not None
        assert seat["key"] == "cli"
    else:
        assert seat is None


def test_check_team(shared_files, tmp_path):
    manifest = tmp_path / "a.toml"
    write_manifest(shared_files, manifest, "a", False, tmp_path)
    proc = FakeProc(shared_files.clock, files=shared_files)
    proc.programs.update({name: lambda request: (0, Result(0)) for name in ("git", "make")})
    out = StringIO()
    failure = Mock()
    ports = CheckPorts(files=shared_files, proc=proc, stdout=lambda: out, home=tmp_path,
                       root=tmp_path, catalog=tmp_path / "catalog", uid=0, env={},
                       package_checks=lambda repo, lanes: [], record_ignore_checks=lambda f: [],
                       failure=failure, find_tool=lambda *a: None)
    check(ports, str(manifest), lambda path: [])
    assert out.getvalue().splitlines() == ["== a", "  FIX  v5.4 landing no longer exists; remove v55 = false"]
    failure.assert_called_once()
