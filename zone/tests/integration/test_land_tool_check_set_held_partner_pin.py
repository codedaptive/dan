# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.set_check import tool_check_set
from dan.landing.checks.set_pins import set_pins
from dan.landing.folders.join import cmd_join
from test_land_tool_check_set import set_setup
from test_land_tool_check_set_chain import chain_case
from test_landing_sets_held import make_held_set_case, standin_ting


@pytest.mark.parametrize("state,word,recorded", [
    pytest.param("joined", "a/A", "held", id="joined-held"),
    pytest.param("folderless", "a", "held", id="folderless-held"),
    pytest.param("joined", "a/A", "missing", id="joined-no-record"),
    pytest.param("folderless", "a", "missing", id="folderless-no-record"),
    pytest.param("joined", "a/A", "unheld", id="joined-unheld"),
    pytest.param("joined", "a/A", "unreadable", id="joined-unreadable"),
    pytest.param("joined", "a@pin", "held", id="pinned-zone-commit"),
])
def test_set_pins_held_partner(chain_case, monkeypatch, state, word, recorded):
    case = chain_case("two")
    held = case.git(case.trees["A"], "rev-parse", "HEAD")
    case.git(case.trees["A"], "commit", "--allow-empty", "-m", "later request")
    request_tip = case.git(case.trees["A"], "rev-parse", "HEAD")
    zone = case.repo.parent / "zone-a"
    case.git(case.repo, "worktree", "add", str(zone), "zone/a")
    case.git(zone, "cherry-pick", held)
    (zone / "unrelated.txt").write_text("later zone work\n")
    case.git(zone, "add", "unrelated.txt")
    case.git(zone, "commit", "-m", "move zone")
    zone_tip = case.git(zone, "rev-parse", "HEAD")
    assert held not in (request_tip, zone_tip)
    partner = f"a@{held}" if word == "a@pin" else word
    monkeypatch.setattr(case.ports, "request_partners", lambda team, zone, wo: [partner] if wo == "B" else [])
    tip = {"held": held, "unheld": request_tip, "unreadable": "not-a-commit"}.get(recorded)
    entries = [{"zone": "a", "request": "rwt-A", "tip": tip}] if tip else []
    monkeypatch.setattr(case.ports.history, "codeteam_ccwuji", lambda *args, **kwargs: {"partners": entries})
    case.team.save_wo({**case.team.wo("A"), "tree": str(case.repo.parent / "missing"),
                       **({"joined": "now"} if state == "joined" else {})})
    members = [{"zone": "a", "wo": "A"}, {"zone": "b", "wo": "B"}]
    b_tip = case.git(case.trees["B"], "rev-parse", "HEAD")
    assert set_pins(case.ports, case.team, members) == [
        f"a:A@{held if recorded == 'held' else zone_tip}", f"b:B@{b_tip}"]


@pytest.mark.parametrize("recorded", [
    pytest.param(True, id="held-joined-partner"),
    pytest.param(False, id="missing-record-mismatch-advice"),
])
def test_tool_check_set_and_join_held_partner(tmp_path, monkeypatch, capsys, recorded):
    ports, team, git, repo, app, web, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin")
    standin_ting(tmp_path, ports)
    zone = tmp_path / "zwt/web"
    git(zone, "cherry-pick", git(web, "rev-parse", "HEAD"))
    git(zone, "commit", "--amend", "-m", "joined web")
    held = git(zone, "rev-parse", "HEAD")
    git(app, "merge", "--no-ff", "--no-edit", held)
    (zone / "web/unrelated").write_text("later web work\n")
    git(zone, "add", "web/unrelated")
    git(zone, "commit", "-m", "move web zone")
    zone_tip = git(zone, "rev-parse", "HEAD")
    team.save_wo({**team.wo("WEB"), "joined": "now", "tree": str(tmp_path / "missing")})
    real_status = ports.history.codeteam_ccwuji

    def status(args, *a, **kw):
        answer = real_status(args, *a, **kw)
        if args == ["status"] and Path(a[0]) == app:
            answer["partners"] = ([{"zone": "web", "request": "rwt-WEB", "tip": held}]
                                  if recorded else [])
        return answer

    monkeypatch.setattr(ports.history, "codeteam_ccwuji", status)
    before_tree = git(app, "rev-parse", "HEAD^{tree}")
    assert tool_check_set(ports, team, "pair") == 0
    row = json.loads((team.dir / "checks" / "APP.jsonl").read_text().splitlines()[-1])
    assert f"web:WEB@{held if recorded else zone_tip}" in row["pins"]
    if recorded:
        assert row["composed_tree"] == before_tree
        capsys.readouterr()
        with pytest.raises(SystemExit) as moved:
            cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert moved.value.code == 3
        output = capsys.readouterr().out
        assert "tool-check carried" in output
        assert "tool-check not carried" not in output
        assert cmd_join(ports, team, SimpleNamespace(wo=wo)) in (None, 0)
        assert "joined APP" in capsys.readouterr().out
    else:
        assert row["composed_tree"] != before_tree
        app_zone = tmp_path / "zwt/app"
        (app_zone / "another").write_text("later app work\n")
        git(app_zone, "add", "another")
        git(app_zone, "commit", "-m", "move app zone")
        capsys.readouterr()
        with pytest.raises(SystemExit) as moved:
            cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert moved.value.code == 3
        output = capsys.readouterr().out
        head_tree = git(app, "rev-parse", "HEAD^{tree}")
        assert (f"tool-check not carried: the folder's HEAD tree {head_tree} is not the row's composed tree "
                f"{row['composed_tree']}") in output
        assert "its pin moved" not in output
