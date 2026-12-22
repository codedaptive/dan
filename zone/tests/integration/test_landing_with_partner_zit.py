# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.folders import join as joining
from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import SETS_FILE
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.records import save_record
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("partner", [True, False], ids=["with-partner", "no-partner"])
def test_zit_with_request_partner(tmp_path, monkeypatch, partner):
    ports, team, git, repo, app, web, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge" if partner else "outside_set",
        Path(__file__).resolve().parents[3] / "bin",
    )
    save_record(ports, team.dir / SETS_FILE, {})
    team.m["land"]["jin"] = 0
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    assert tool_check(ports, team, app, wo, []) == 0
    assert tool_check(ports, team, web, "WEB", []) == 0
    joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
    joining.cmd_join(ports, team, SimpleNamespace(wo="WEB"))
    web_tip = git(repo, "rev-parse", "zone/web")
    tool = tmp_path / "external-bin"
    tool.mkdir()
    runner = tool / "zone-tool"
    runner.write_text('#!/bin/sh\nshift 9\nexec "$@"\n')
    runner.chmod(0o755)
    ports.here = tool
    team.m["lanes"][0]["test"] = "test -f app/file" + (" && test -f web/file" if partner else "")
    try:
        cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as stopped:
        exit_code = stopped.code
    else:
        exit_code = 0
    assert exit_code == 0
    row = read_landing_rows(team, ports=ports)[-1]
    assert row["zit"] == "zone/app"
    assert row["passed"] is True
    if partner:
        assert row["with"] == {"web": web_tip}
        git(repo, "merge-base", "--is-ancestor", git(repo, "rev-parse", "zone/app"), row["commit"])
        git(repo, "merge-base", "--is-ancestor", web_tip, row["commit"])
    else:
        assert "with" not in row
