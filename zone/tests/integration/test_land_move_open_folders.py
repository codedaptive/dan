# codechi:test zit
import json
from contextlib import ExitStack
from types import SimpleNamespace

import pytest

from dan.landing.cases.publish_web import publish_web
from dan.landing.cases.real_join_case import real_join_case
from dan.landing.folders import join as joining
from dan.landing.land_files import LANDING_FILE, MOVES_FILE
from dan.landing.moves.publish import move_published_zones


@pytest.mark.parametrize(
    "scenario",
    ["open-folder-moves", "folder-untouched", "join-clean", "join-conflicted", "zit-lock", "landing-hold"],
)
def test_move_published_zones_with_open_request(tmp_path, monkeypatch, request, capfd, scenario):
    case = real_join_case(tmp_path, monkeypatch, request.addfinalizer, neighbour=True)
    repo, git, ports, team, tree = case.repo, case.git, case.ports, case.team, case.tree
    app = tmp_path / "zwt/app"
    if scenario == "join-conflicted":
        (app / "app/own.py").write_text("from app.zone import zone\n\ndef own():\n    return zone() + 20\n")
        git(app, "add", "app/own.py")
        git(app, "commit", "-m", "conflicting zone change")
    before_zone = git(repo, "rev-parse", "zone/app")
    before_head = git(tree, "rev-parse", "HEAD")
    before_content = (tree / "app/own.py").read_text()
    published = publish_web(case)
    assert published != case.old
    with ExitStack() as stack:
        if scenario == "zit-lock":
            stack.enter_context(ports.history.zit_lock(repo, "zone/app", wait=False))
        if scenario == "landing-hold":
            (team.dir / LANDING_FILE).write_text(json.dumps({"zone": "app", "change_id": "app-change"}))
        move_published_zones(ports, team, "web", "web-change", "publish")
    record = team.dir / MOVES_FILE
    moves = json.loads(record.read_text()) if record.exists() else {}
    moved = git(repo, "rev-parse", "zone/app")
    if scenario in ("zit-lock", "landing-hold"):
        assert moved == before_zone
        assert git(app, "rev-parse", "HEAD") == before_zone
        assert moves["app"] == "later"
        return
    assert moved != before_zone
    assert git(app, "rev-parse", "HEAD") == moved
    git(repo, "merge-base", "--is-ancestor", published, moved)
    assert "app" not in moves
    if scenario == "folder-untouched":
        assert git(tree, "rev-parse", "HEAD") == before_head
        assert (tree / "app/own.py").read_text() == before_content
        assert before_content == "from app.zone import zone\n\ndef own():\n    return zone() + 10\n"
        assert git(tree, "status", "--porcelain") == ""
    if scenario not in ("join-clean", "join-conflicted"):
        return
    capfd.readouterr()
    if scenario == "join-conflicted":
        with pytest.raises(SystemExit) as error:
            joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
        assert error.value.code == 2
        captured = capfd.readouterr()
        assert "app/own.py" in captured.out + captured.err
        assert git(repo, "rev-parse", "zone/app") == moved
        return
    assert joining.cmd_join(ports, team, SimpleNamespace(wo="R")) is None
    joined = git(repo, "rev-parse", "zone/app")
    assert joined != moved
    git(repo, "merge-base", "--is-ancestor", moved, joined)
    git(repo, "merge-base", "--is-ancestor", published, joined)
    assert git(repo, "show", "zone/app:app/own.py") == before_content.rstrip("\n")
