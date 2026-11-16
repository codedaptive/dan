"""G7 slow-test flags, records and follow-ups through the real g7_slow_tests, slow_tests_flag and report_slow_tests."""
import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]


def environment(home):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


loader = importlib.machinery.SourceFileLoader("cl_v55_g7_slow_integration", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with tempfile.TemporaryDirectory(prefix="g7-slow-load-") as load_dir:
    with patch.dict(os.environ, environment(Path(load_dir) / "home"), clear=True):
        loader.exec_module(cl)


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
    write_record(folder, "web", "one web CLASS=land", web, **extra)


def log_rows(team):
    path = team.dir / "landed.log"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def assert_no_flag(team):
    assert log_rows(team) == []
    assert not (team.dir / "slow-tests.json").exists()
    team.notify.assert_not_called()


def test_over_limit_opens_followup_and_notifies(landing):
    team, rec, folder = landing
    records(folder, 600, 360)
    cl.g7_slow_tests(team, folder, rec)

    rows = log_rows(team)
    assert len(rows) == 1
    assert rows[0]["g7"] == "change"
    assert rows[0]["commit"] == "commit123456"
    assert rows[0]["slow_tests"] == {
        "total_s": 960, "limit_s": 900,
        "steps": [{"step": "tests app (app)", "run_s": 600, "queued_s": 0},
                  {"step": "tests web (web)", "run_s": 360, "queued_s": 0}],
    }
    followups = json.loads((team.dir / "slow-tests.json").read_text())
    assert len(followups) == 1
    assert followups[0]["id"] == "slow#1"
    assert followups[0]["zone"] == "app"
    assert followups[0]["state"] == "open"
    assert followups[0]["from"] == {"wo": "zone/app", "stage": "G7", "commit": "commit123456"}
    assert team.notify.call_count == 2
    request, note = [call.args for call in team.notify.call_args_list]
    assert request[:2] == ("Coord-app", "REQUEST")
    assert request[2].startswith("SLOW TESTS FOLLOW-UP slow#1")
    assert "next squash" in request[2]
    assert note[:2] == ("Orc-test", "NOTE")


def test_exact_limit_does_not_flag(landing):
    team, rec, folder = landing
    records(folder, 450, 450)
    cl.g7_slow_tests(team, folder, rec)
    assert_no_flag(team)


def test_one_second_over_limit_flags(landing):
    team, rec, folder = landing
    records(folder, 451, 450)
    cl.g7_slow_tests(team, folder, rec)
    rows = log_rows(team)
    assert len(rows) == 1
    assert rows[0]["slow_tests"]["total_s"] == 901


def test_queue_wait_is_not_added_to_run_time(landing):
    team, rec, folder = landing
    records(folder, 400, 400, queued=300)
    cl.g7_slow_tests(team, folder, rec)
    assert_no_flag(team)


def test_queue_wait_is_not_subtracted_from_run_time(landing):
    team, rec, folder = landing
    records(folder, 500, 500, queued=300)
    cl.g7_slow_tests(team, folder, rec)
    rows = log_rows(team)
    assert len(rows) == 1
    assert rows[0]["slow_tests"]["total_s"] == 1000


def test_record_before_landing_is_not_counted(landing):
    team, rec, folder = landing
    write_record(folder, "old", "app integration", 900, time="2026-01-01T11:59:59+00:00")
    records(folder, 400, 400)
    cl.g7_slow_tests(team, folder, rec)
    assert_no_flag(team)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
