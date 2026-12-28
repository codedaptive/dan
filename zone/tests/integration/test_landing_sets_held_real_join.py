# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders import join as joining
from dan.landing.wo_trees import cut
from test_landing_sets_held import make_held_set_case


def test_real_member_join_clears_stale_partner_copy(tmp_path, monkeypatch, capsys):
    ports, team, git, repo, _, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "outside_set", Path(__file__).resolve().parents[3] / "bin", setup_ready=True)
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    (web / "app").mkdir(exist_ok=True)
    (web / "app/stale").write_text("app work\n")
    git(web, "add", "--sparse", "app/stale")
    git(web, "commit", "-m", "old app work\n\nWuji-Zone: app\nWuji-Request: rwt-APP0")
    stale = git(web, "rev-parse", "HEAD")
    zone = tmp_path / "zwt/app"
    (zone / "app").mkdir(exist_ok=True)
    (zone / "app/stale").write_text("app work\n")
    git(zone, "add", "app/stale")
    git(zone, "commit", "-m", "new app work\n\nWuji-Zone: app\nWuji-Request: rwt-APP0")
    args = SimpleNamespace(zone="app", wo="APP", goal="g", done="d", with_=["web/WEB"])
    with pytest.raises(SystemExit) as refused:
        cut.cmd_wo_cut(ports, team, args)
    assert refused.value.code == 1
    stderr = capsys.readouterr().err
    assert stale in stderr
    assert f"codeteam-land {team.manifest} join WEB" in stderr

    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="WEB"))
    except SystemExit as stopped:
        join_code = stopped.code
    else:
        join_code = 0
    join_output = capsys.readouterr().out
    if join_code == 3 and join_output.startswith("moved WEB"):
        try:
            joining.cmd_join(ports, team, SimpleNamespace(wo="WEB"))
        except SystemExit as stopped:
            join_code = stopped.code
        else:
            join_code = 0
        join_output += capsys.readouterr().out
    try:
        cut.cmd_wo_cut(ports, team, args)
    except SystemExit as stopped:
        pytest.fail(f"join WEB exited {join_code}: {join_output}; wo-cut exited {stopped.code}: "
                    f"{capsys.readouterr().err}")
    assert team.wo_file("APP").exists()
