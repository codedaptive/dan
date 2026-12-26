# codechi:test zit
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.team import RequestTeam
from dan.landing.checks.command import tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.folders.set_command import cmd_set
from dan.landing.land_files import SETS_FILE
from dan.model.errors import JjError
from test_landing_sets_held import make_held_set_case
from tests.unit.landing_cases import landing_case


@pytest.mark.parametrize("closed", [("X",), ("A",), ("A", "B")], ids=["unnamed", "partial", "last"])
def test_release_closed_requests(landing_case, tmp_path, closed):
    from dan.landing.folders.release_closed_requests import release_closed_requests

    ports, _ = landing_case
    ports.files = LocalFiles()
    team = RequestTeam(ports, root=tmp_path)
    members = [{"zone": "app", "wo": "A"}, {"zone": "web", "wo": "B"}]
    path = team.dir / SETS_FILE
    original_set = {"pair": {"named": "first", "members": members}}
    team.save_record(path, original_set)
    records = {wo: {"wo": wo, "zone": zone, "tree": str(tmp_path / wo), "workspace": wo,
                    "partners": ["partner"], "v55_set": "pair", "merge_parents": ["base", "partner"]}
               for wo, zone in (("A", "app"), ("B", "web"), ("X", "app"))}
    for rec in records.values():
        team.save_wo(rec)
    release = Mock()
    ports.history.release_folder = release

    release_closed_requests(ports, team, [records[wo].copy() for wo in closed])

    release.assert_not_called()
    for wo in records:
        rec = team.wo(wo)
        if wo in closed and wo != "X":
            assert not {"partners", "v55_set", "merge_parents"} & rec.keys()
        else:
            assert rec == records[wo]
    sets = json.loads(ports.files.read_text(path))
    if closed == ("X",):
        assert sets == original_set
    elif closed == ("A",):
        assert next(m for m in sets["pair"]["members"] if m["wo"] == "A")["outcome"] == "released"
        assert next(m for m in sets["pair"]["members"] if m["wo"] == "B").get("outcome") != "released"
    else:
        assert "pair" not in sets
        assert ports.files.exists(team.dir / "sets/pair.retired.json")
        retired = json.loads(ports.files.read_text(team.dir / "sets/pair.retired.json"))
        assert {m["wo"]: m["outcome"] for m in retired["members"]} == {"A": "released", "B": "released"}


@pytest.mark.skipif(shutil.which("ccwuji") is None, reason="ccwuji is not on PATH")
@pytest.mark.parametrize("end_state", ["live", "retired"])
def test_released_request_joins_without_live_set_partners(tmp_path, monkeypatch, capsys, end_state):
    ports, team, _, _, app, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "set_partner_order" if end_state == "live" else "on_full_merge",
        Path(__file__).resolve().parents[3] / "bin"
    )
    ports.history.wuji.join(web)
    web_rec = team.wo("WEB")
    web_rec["joined"] = "2026-12-25"
    team.save_wo(web_rec)
    app_rec = team.wo("APP")
    app_rec.update(v55_set="pair", merge_parents=["base", "web"])
    team.save_wo(app_rec)
    if end_state == "live":
        core_rec = team.wo("CORE")
        core_rec.update(partners=["web"], v55_set="pair", merge_parents=["base", "web"])
        team.save_wo(core_rec)
        real_release = ports.history.release_folder

        def release(folder):
            if folder == core_rec["tree"]:
                raise JjError("release refused")
            return real_release(folder)

        monkeypatch.setattr(ports.history, "release_folder", release)
        with pytest.raises(SystemExit) as error:
            cmd_set(ports, team, SimpleNamespace(end=True, name="pair", members=[]))
        assert error.value.code == 5
        members = json.loads(ports.files.read_text(team.dir / SETS_FILE))["pair"]["members"]
    else:
        cmd_set(ports, team, SimpleNamespace(end=True, name="pair", members=[]))
        assert "pair" not in json.loads(ports.files.read_text(team.dir / SETS_FILE))
        members = json.loads(ports.files.read_text(team.dir / "sets/pair.retired.json"))["members"]
    assert next(m for m in members if m["wo"] == "APP")["outcome"] == "released"
    assert not {"partners", "v55_set", "merge_parents"} & team.wo("APP").keys()
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    assert tool_check(ports, team, app, "APP", []) == 0
    joins = []
    real_join = ports.history.join

    def join(*args, **kwargs):
        joins.append(kwargs["with_"])
        return real_join(*args, **kwargs)

    monkeypatch.setattr(ports.history, "join", join)
    try:
        cmd_join(ports, team, SimpleNamespace(wo="APP"))
    except SystemExit as error:
        exit_code = error.code
    else:
        exit_code = 0
    assert exit_code == 0, capsys.readouterr().out
    assert joins and all(not partners for partners in joins)
    record_path = team.wo_file("APP")
    if not record_path.exists():
        record_path = record_path.with_suffix(".retired.json")
    assert not {"partners", "v55_set"} & json.loads(record_path.read_text()).keys()
