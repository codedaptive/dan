"""G7 slow-test flags, records and follow-ups through the real g7_slow_tests, slow_tests_flag and report_slow_tests."""
import importlib
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")
environment = setup.environment
with tempfile.TemporaryDirectory(prefix="g7-slow-load-") as load_dir:
    cl = setup.load_entry("cl_v55_g7_slow_integration", run=None, env=environment(Path(load_dir) / "home"),
                          clear=True, register=True)


@pytest.fixture
def landing(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\norchestrator = "Orc-test"\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    with patch.dict(os.environ, environment(home), clear=True):
        team = cl.Team(manifest)
        team.notify = Mock()
        rec = {"change_id": "change", "commit": "commit123456", "zone": "app",
               "time": "2026-01-01T12:00:00+00:00",
               "g7": [{"step": "tests app (app)", "command": "zone-tool job --key 'app integration'"},
                      {"step": "tests web (web)", "command": "make zone-test-one DIR=web"}]}
        yield team, rec, tmp_path


def write_record(folder, name, key, seconds, **extra):
    record = {"key": key, "group": "integration", "time": "2026-01-01T13:00:00+00:00",
              "seconds": seconds, "result": "PASS"} | extra
    (folder / f".test-record-{name}.json").write_text(json.dumps(record))


def records(folder, app, web, **extra):
    write_record(folder, "app", "app integration", app, **extra)
    write_record(folder, "web", "one web CLASS=land", web, time="2026-01-01T13:10:00+00:00", **extra)


def log_rows(team):
    path = team.dir / "landed.log"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


@pytest.mark.parametrize("test_records, expected", [
    pytest.param(
        [("app", "app integration", 800, {}),
         ("web", "one web CLASS=land", 600, {"time": "2026-01-01T13:08:00+00:00"})],
        {"total_s": 1080, "limit_s": 900,
         "steps": [{"step": "tests app (app)", "run_s": 800, "queued_s": 0},
                   {"step": "tests web (web)", "run_s": 600, "queued_s": 0}]},
        id="overlapping-wall-time",
    ),
    pytest.param(
        [("app", "app integration", 1200, {"build_seconds": 250})],
        {"total_s": 950, "limit_s": 900,
         "steps": [{"step": "tests app (app)", "run_s": 950, "queued_s": 0, "build_s": 250}]},
        id="exclude-build-time",
    ),
])
def test_slow_flag_wall_and_build(landing, test_records, expected):
    team, rec, folder = landing
    for name, key, seconds, extra in test_records:
        write_record(folder, name, key, seconds, **extra)
    cl.g7_slow_tests(team, folder, rec)
    assert log_rows(team)[0]["slow_tests"] == expected


@pytest.mark.parametrize("batch, expected_g7, expected_commit, expected_from, single_zone", [
    pytest.param(None, "change", "commit123456",
                 {"wo": "zone/app", "stage": "G7", "commit": "commit123456"}, "app", id="single"),
    pytest.param(
        {"batch": [{"change_id": "change-a", "commit": "commit-a", "zone": "app",
                    "position": "position-a", "changed": ["app/a.py"]},
                   {"change_id": "change-b", "commit": "commit-b", "zone": "web",
                    "position": "position-b", "changed": ["web/b.py"]}],
         "position": "batch-position", "base": "base", "changed": ["app/a.py", "web/b.py"],
         "time": "2026-01-01T12:00:00+00:00"},
        "change-a, change-b", "batch-position",
        {"wo": "zone/app, zone/web", "stage": "G7", "commit": "batch-position"}, None, id="batch"),
])
def test_over_limit_names_landing_and_opens_followup(landing, batch, expected_g7, expected_commit,
                                                       expected_from, single_zone):
    team, rec, folder = landing
    if batch is not None:
        rec = {**batch, "g7": rec["g7"]}
    records(folder, 600, 360)
    cl.g7_slow_tests(team, folder, rec)

    rows = log_rows(team)
    assert len(rows) == 1
    assert rows[0]["g7"] == expected_g7
    assert rows[0]["commit"] == expected_commit
    assert rows[0]["slow_tests"] == {
        "total_s": 960, "limit_s": 900,
        "steps": [{"step": "tests app (app)", "run_s": 600, "queued_s": 0},
                  {"step": "tests web (web)", "run_s": 360, "queued_s": 0}],
    }
    followups = json.loads((team.dir / "slow-tests.json").read_text())
    assert len(followups) == 1
    assert followups[0]["from"] == expected_from
    if single_zone is not None:
        assert followups[0]["id"] == "slow#1"
        assert followups[0]["zone"] == single_zone
        assert followups[0]["state"] == "open"
        assert team.notify.call_count == 2
        request, note = [call.args for call in team.notify.call_args_list]
        assert request[:2] == ("Coord-app", "REQUEST")
        assert request[2].startswith("SLOW TESTS FOLLOW-UP slow#1")
        assert "next squash" in request[2]
        assert note[:2] == ("Orc-test", "NOTE")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
