# codechi:test zit
import json
from types import SimpleNamespace

import pytest
from dan.testing.real_join_case import real_join_case

from dan.landing.folders import join as joining


@pytest.mark.parametrize("scenario", ["spent-retries", "partner-file-reached", "partner-then-intersecting",
                                      "unresolved-stops"])
def test_join_after_repeated_moves(tmp_path, monkeypatch, request, capfd, scenario):
    partner = scenario not in ("spent-retries", "unresolved-stops")
    case = real_join_case(tmp_path, monkeypatch, request.addfinalizer, partner=partner, partner_test=partner)
    repo, git, ports, team = case.repo, case.git, case.ports, case.team
    calls = []
    zone_tips = []
    join = ports.history.join

    def join_after_move(*args, **kwargs):
        calls.append(None)
        if scenario == "spent-retries":
            (repo / "README.md").write_text(f"move {len(calls)}\n")
            git(repo, "add", "README.md")
            git(repo, "commit", "-m", "docs move")
        elif scenario == "partner-file-reached" and len(calls) == 1:
            (repo / "app/test_partner.py").write_text(
                "from web.partner import partner\n\ndef test_partner():\n    assert partner() == 3\n")
            git(repo, "add", "app/test_partner.py")
            git(repo, "commit", "-m", "partner test move")
        elif scenario == "partner-then-intersecting" and len(calls) == 1:
            (case.web / "web/extra.py").write_text("def extra():\n    return 1\n")
            git(case.web, "add", "web/extra.py")
            git(case.web, "commit", "-m", "partner move")
            return join(*args, **kwargs)
        elif scenario == "unresolved-stops" and len(calls) == 1:
            (repo / "app/util.py").write_text("import json\n\ndef util():\n    return json.dumps(1)\n")
            git(repo, "add", "app/util.py")
            git(repo, "commit", "-m", "util move")
        elif scenario == "partner-then-intersecting" and len(calls) == 2:
            (repo / "app/zone.py").write_text("def zone():\n    return 2\n")
            git(repo, "add", "app/zone.py")
            git(repo, "commit", "-m", "zone move")
        else:
            return join(*args, **kwargs)
        zone_tips.append(git(repo, "rev-parse", "HEAD"))
        git(repo, "update-ref", "refs/heads/zone/app", zone_tips[-1],
            zone_tips[-2] if len(zone_tips) > 1 else case.old)
        return join(*args, **kwargs)

    ports.history.join = join_after_move
    exit_code = None
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
    except SystemExit as error:
        exit_code = error.code

    rows = [json.loads(line) for line in case.checks.read_text().splitlines()]
    assert exit_code == (7 if scenario == "spent-retries" else 3)
    assert zone_tips
    assert git(repo, "rev-parse", "zone/app") == zone_tips[-1]
    assert git(repo, "show", "zone/app:app/own.py") == "from app.zone import zone\n\ndef own():\n    return zone()"
    assert not ports.jin.calls
    if scenario == "spent-retries":
        assert len(rows) > 1
        assert rows[-1]["tree"] == git(case.tree, "rev-parse", "HEAD^{tree}")
    elif scenario in ("partner-file-reached", "unresolved-stops"):
        assert len(calls) == 1
        assert rows == [case.original]
        if scenario == "unresolved-stops":
            printed = capfd.readouterr()
            line = printed.out + printed.err
            assert "not compared" in line and "unresolved" in line
            assert "resolution rules in Ting's project config" in line
    else:
        assert len(calls) == 2
        assert len(rows) == 2
        assert rows[1]["own_diff"] == case.original["own_diff"]
        assert rows[1]["carried_from"] == case.original["tree"]
