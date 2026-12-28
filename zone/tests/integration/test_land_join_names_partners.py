# codechi:test zit
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders import join as joining, partners
from dan.model.history import JoinResult
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from test_land_folders_ccwuji_join import isolate_jobs


@pytest.mark.parametrize("words,rows,expected", [
    pytest.param(
        ["web/W"],
        [{"zone": "web", "request": "rwt-W", "tip": "d4b7b724" + "a" * 32}],
        "joined wo1: zone/app with web/W d4b7b724",
        id="request-partner",
    ),
    pytest.param(
        ["web/W", "db"],
        [{"zone": "web", "request": "rwt-W", "tip": "d4b7b724" + "a" * 32},
         {"zone": "db", "tip": "12345678" + "b" * 32}],
        "joined wo1: zone/app with web/W d4b7b724, db 12345678",
        id="request-and-zone-partners",
    ),
])
def test_join_names_partners(tmp_path, monkeypatch, capsys, words, rows, expected):
    ports = folder_case(now=lambda: "now")
    team = RequestTeam(ports, tmp_path)
    ports.git_history.init(str(team.repo))
    ports.files.ensure_folder(tmp_path / "tree")
    team.save_wo({"wo": "wo1", "zone": "app", "tree": str(tmp_path / "tree"),
                  "workspace": "wo1", "bookmark": "zone/app", "partners": words})
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.history.join = Mock(return_value=JoinResult("joined", {}, None))
    ports.history.codeteam_ccwuji = Mock(return_value={"partners": rows})
    ports.history.wuji.status = Mock(return_value={"partners": rows})
    ports.request_partners = lambda *_: words
    ports.zone_set = lambda *_: None
    ports.git = lambda tree, *args, **kwargs: SimpleNamespace(stdout="boundary\n")
    ports.proc.programs["git"] = lambda call: (0, Result(0, b"" if "status" in call.argv else b"boundary\n"))
    ports.join_base = lambda base: {}
    ports.wuji_base = lambda tree: None
    ports.wuji_partner = partners.wuji_partner
    ports.not_joined = lambda *args: partners.not_joined(ports, *args)
    monkeypatch.setattr(joining, "require_tool_check", Mock(return_value={}))

    assert joining.cmd_join(ports, team, SimpleNamespace(wo="wo1")) in (None, 0)
    assert expected in capsys.readouterr().out.splitlines()
