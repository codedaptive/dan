"""Absorb a request's edits without rewriting its zone's history."""
import importlib
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_absorb_own")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


@pytest.mark.parametrize("own_before,own_fixed,zone_before,zone_fixed", [
    pytest.param("request work\n", "request fixed\n", "zone work\n", "zone unsaved\n", id="plain-request"),
])
def test_absorb_own_commits(tmp_path, own_before, own_fixed, zone_before, zone_fixed):
    with setup.v55_team(tmp_path, cl) as team:
        cfg = cl.jj_config(team)
        cl.ensure_jj_repo(team, cfg)
        zone, _ = cl.ensure_zone_folder(team, "app", cfg)

        def jj(*args, cwd=zone):
            return subprocess.run([JJ, "--no-pager", *args], cwd=cwd, env=dict(os.environ, JJ_CONFIG=str(cfg)),
                                  check=True, capture_output=True, text=True).stdout.strip()

        (zone / "app/zone.txt").write_text(zone_before)
        jj("describe", "-m", "zone work")
        jj("bookmark", "set", "zone/app", "-r", "@")
        boundary = jj("log", "--no-graph", "-r", "zone/app", "-T", "commit_id")
        zone_history = jj("log", "--no-graph", "-r", "::zone/app", "-T", 'commit_id ++ "\\n"')
        request = team.root / "wo/app/wo-1"
        request.parent.mkdir(parents=True)
        cl.codeteam_jj.add_request_folder(team.repo, zone, request, "rwt-wo-1", "zone/app", ["app"], config=cfg)
        team.save_wo({"wo": "wo-1", "zone": "app", "tree": str(request), "workspace": "rwt-wo-1",
                      "bookmark": "zone/app", "zone_boundary": boundary})
        (request / "app/a.txt").write_text(own_before)
        jj("commit", "-m", "request work", cwd=request)
        (request / "app/a.txt").write_text(own_fixed)
        (request / "app/zone.txt").write_text(zone_fixed)

        assert cl.cmd_absorb(team, SimpleNamespace(wo="wo-1")) in (None, 0)

        assert jj("file", "show", "-r", "@-", "app/a.txt", cwd=request) == "request fixed"
        assert "+request fixed" in jj("diff", "-r", "@-", "--git", cwd=request)
        assert jj("log", "--no-graph", "-r", "::zone/app", "-T", 'commit_id ++ "\\n"') == zone_history
        assert jj("file", "show", "-r", "@-", "app/zone.txt", cwd=request) == "zone work"
        assert jj("file", "show", "-r", "@", "app/zone.txt", cwd=request) == "zone unsaved"
        assert "zone.txt" in jj("diff", "--summary", "-r", "@", cwd=request)
