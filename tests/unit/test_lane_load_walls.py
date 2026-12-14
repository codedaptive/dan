import json

import pytest

from lane_walls import load_walls


def test_loader_names_are_private():
    import lane_walls

    assert {"sys", "importlib", "_here", "_lib", "_spec", "_loader"}.isdisjoint(vars(lane_walls))


@pytest.mark.parametrize("home_arg,field,expected", [
    ("team_json", "lanes", {"other": {"path": "other-zone"}}),
    ("codeteam_home", "zone_docs", {"GUIDE": "other-zone"}),
    ("manifest", "orchestrator_owns", ("private",)),
])
def test_load_walls_home_paths(tmp_path, monkeypatch, home_arg, field, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "team.json").write_text(json.dumps({"lanes": {"other": {"path": "other-zone"}}}))
    (tmp_path / "ch" / "zone").mkdir(parents=True)
    (tmp_path / "ch" / "zone" / "zone-docs.json").write_text(json.dumps({"GUIDE": "other-zone"}))
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "team.toml").write_text('orchestrator_owns = ["private"]\n')
    paths = {"team_json": str(tmp_path / "t" / "team.json"),
             "codeteam_home": str(tmp_path / "ch"), "manifest": str(tmp_path / "m" / "team.toml")}
    paths[home_arg] = {"team_json": "~/t/team.json", "codeteam_home": "~/ch", "manifest": "~/m/team.toml"}[home_arg]
    walls = load_walls(lane="shared", zone="shared-zone", owns=(), **paths)
    assert getattr(walls, field) == expected
