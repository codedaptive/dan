"""RIT: zone's real landing refusals reach v2's patrol through queue-run.log."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
ROOT = Path(__file__).resolve().parents[2]
NOW = 1_700_000_000.0


@pytest.fixture
def refusal_boundary(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    repo = tmp_path / "repo"
    repo.mkdir()
    land = tmp_path / "land"
    (land / "wo").mkdir(parents=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               SSH_AUTH_SOCK=str(tmp_path / "ssh.sock"), CODETEAM_QUEUE_DIR=str(tmp_path / "queue"))
    monkeypatch.syspath_prepend(str(ROOT / "v2"))
    from codeteam2.queue_refusals import queue_refusals

    loader = importlib.machinery.SourceFileLoader("land_refusal_texts_rit", str(ROOT / "bin/codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    zone = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, loader.name, zone)
    with patch.dict(os.environ, env, clear=True):
        # Import's launchctl probe is not part of the interface; the refusal paths below use real Git.
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")):
            loader.exec_module(zone)

        def git(*args):
            return subprocess.run(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                cwd=repo, check=True, capture_output=True, text=True,
            ).stdout.strip()

        git("init", "-q", "-b", "main")
        git("commit", "-q", "--allow-empty", "-m", "scratch seed")
        tip = git("rev-parse", "HEAD")
        git("branch", "landing")
        git("branch", "integration")
        team = SimpleNamespace(repo=repo, dir=land, lab=False, v55=True,
                               landing="landing", integration="integration")
        team.wo_file = lambda wo: land / "wo" / f"{wo}.json"
        team.wo = lambda wo: json.loads(team.wo_file(wo).read_text())
        # A set-aside entry leaves a landed.log row with its reason, as Team.log writes it.
        team.log = lambda row: (land / "landed.log").open("a").write(json.dumps(row) + "\n")
        yield zone, queue_refusals, team, tip, git


@pytest.mark.parametrize("cause", ["stale-records", "checked-out", "failed-move", "legacy-orc"])
def test_zone_refusal_texts_are_classified_by_v2_patrol(refusal_boundary, tmp_path, capsys, cause):
    zone, queue_refusals, team, tip, git = refusal_boundary
    entry = {"wo": "scratch", "wos": ["scratch"], "tip": tip, "base": tip,
             "zones": ["app"], "review": "land"}
    if cause == "stale-records":
        del entry["zones"]
    team.wo_file("scratch").write_text(json.dumps({"zone": "orc" if cause == "legacy-orc" else "app"}))
    queued = tmp_path / "entry.json"
    queued.write_text(json.dumps(entry))

    if cause == "checked-out":
        git("checkout", "-q", "integration")
        with pytest.raises(SystemExit) as caught:
            zone.land_entry(team, queued)
        assert caught.value.code == 5
    elif cause == "failed-move":
        # The branch exists, so an update expecting an absent ref must fail without moving it.
        assert zone.move_landing(team, tip, "0" * 40) is False
    else:
        assert zone.land_entry(team, queued) == 5

    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.strip()
    refusal = output.err.strip().splitlines()[-1]
    log = team.dir / "queue-run.log"
    log.write_text(output.err + "\n\n")
    os.utime(log, (NOW, NOW))
    assert queue_refusals(team.dir, NOW) == [f"LANDING REFUSED: {refusal}"]
