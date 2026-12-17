# codechi:test zit
import json

import pytest

from dan.hooks.zone_guard.ownership import load_walls


def test_loader_names_are_private():
    from dan.paths import walls as lane_walls

    assert {"sys", "importlib", "_here", "_lib", "_spec", "_loader"}.isdisjoint(vars(lane_walls))


@pytest.mark.parametrize("home_arg,field,expected", [
    ("team_json", "lanes", {"other": {"path": "other-zone"}}),
    ("codeteam_home", "zone_docs", {"GUIDE": "other-zone"}),
    ("manifest", "orchestrator_owns", ("private",)),
])
def test_load_walls_home_paths(tmp_path, shared_files, home_arg, field, expected):
    shared_files.ensure_folder((tmp_path / "t"))
    shared_files.write((tmp_path / "t" / "team.json"), json.dumps({"lanes": {"other": {"path": "other-zone"}}}))
    shared_files.ensure_folder((tmp_path / "ch" / "zone"))
    shared_files.write((tmp_path / "ch" / "zone" / "zone-docs.json"), json.dumps({"GUIDE": "other-zone"}))
    shared_files.ensure_folder((tmp_path / "m"))
    shared_files.write((tmp_path / "m" / "team.toml"), 'orchestrator_owns = ["private"]\n')
    paths = {"team_json": str(tmp_path / "t" / "team.json"),
             "codeteam_home": str(tmp_path / "ch"), "manifest": str(tmp_path / "m" / "team.toml")}
    paths[home_arg] = {"team_json": "~/t/team.json", "codeteam_home": "~/ch", "manifest": "~/m/team.toml"}[home_arg]
    walls = load_walls(read_text=shared_files.read_text, read_manifest=shared_files.read_manifest,
                       expand=shared_files.expanduser, lane="shared", zone="shared-zone", owns=(), **paths)
    assert getattr(walls, field) == expected
