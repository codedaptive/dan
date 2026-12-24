# codechi:test zit
import json
from functools import partial
from io import StringIO

from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.session import CheckPorts
from dan.runtime.check_team.seat_cwds import seat_cwds
from dan.runtime.check_team.setup import check


def test_seat_cwds(init_git_team, tmp_path):
    from dan.runtime.check_team.seat_cwds import seat_cwds

    _, _, make = init_git_team
    session, team = make(extra=f'[[assistants]]\nname = "external"\nexternal = true\n'
                               f'home = {json.dumps(str(tmp_path / "external"))}\n'
                               '[[assistants]]\nname = "guard"\ntier = "exchange"\n')
    team.home.mkdir(parents=True)
    team.team_file.write_text(json.dumps({"lanes": {"runtime": {"path": "runtime"}}}))
    seats = seat_cwds(session, team.manifest)
    assert len(seats) == 3
    assert dict(seats) == {
        "Orc-P": tmp_path / "repo",
        "guard": tmp_path / "team" / "exchange" / "guard",
        "Coord-runtime": tmp_path / "team" / "workcrews" / "runtime",
    }


def test_check_team_rejected_manifest(init_git_team, tmp_path, shared_files):
    _, _, make = init_git_team
    session, team = make()
    manifest = tmp_path / "rejected.toml"
    manifest.write_text(f'product = "p"\nrepo = {json.dumps(str(team.repo))}\n'
                        f'worktree_root = {json.dumps(str(team.root))}\n')
    proc = FakeProc(shared_files.clock, files=shared_files)
    proc.programs.update({name: lambda request: (0, Result(0)) for name in ("git", "make", "launchctl")})
    out = StringIO()
    ports = CheckPorts(files=session.ports.files, proc=proc, stdout=lambda: out, home=tmp_path,
                       root=tmp_path, catalog=tmp_path / "catalog", uid=0, env={},
                       package_checks=lambda repo, lanes: [], record_ignore_checks=lambda f: [],
                       failure=lambda: None, find_tool=lambda *a: None)
    check(ports, str(manifest), seats=partial(seat_cwds, session))
    team.home.mkdir(parents=True)
    team.team_file.write_text(json.dumps({"lanes": {"runtime": {"path": "runtime"}}}))
    check(ports, str(team.manifest), seats=partial(seat_cwds, session))
    lines = out.getvalue().splitlines()
    fixes = [line for line in lines if line.startswith("  FIX  seats: ")]
    assert len(fixes) == 1
    assert "missing 'base'" in fixes[0]
    assert "fix the manifest" in fixes[0]
    header = lines.index("== team", lines.index(fixes[0]) + 1)
    assert any(line.startswith("  INFO mcp_extra:") for line in lines[lines.index(fixes[0]) + 1:header])
    assert any(line.startswith("  ") and len(line.split()) >= 3 and line.split()[1] == "seat"
               for line in lines[header + 1:])
    assert lines[-1] in ("  INFO not halted", "  INFO HALTED")
