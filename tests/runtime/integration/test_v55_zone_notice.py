"""The fallback notice's wording and launch-only emission, with status remaining quiet."""
import json
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("ready", [False, True], ids=["not-ready", "ready"])
def test_say_zone_fallback(runtime_codeteam, v55_zone_team, capsys, ready):
    if ready:
        v55_zone_team.workspace(ours=True)
    rec = {"path": "runtime", "role": "owner", "job": "", "guide": "runtime/AGENTS.md", "repo": "", "ref": "",
           "workdir": "", "owns": [], "test": ""}

    runtime_codeteam.say_zone_fallback(v55_zone_team.team, "runtime", rec)

    captured = capsys.readouterr()
    zone = v55_zone_team.zone
    lane = v55_zone_team.root / "workcrews" / "runtime"
    assert captured.err.splitlines() == ([] if ready else [
        f"lane runtime: zone folder {zone} is not ready; the session starts in {lane} instead"
    ])
    assert captured.out == ""


def test_cmd_status_is_quiet(runtime_codeteam, v55_zone_team, capsys):
    t = v55_zone_team.team
    t.home.mkdir(parents=True)
    t.team_file.write_text(json.dumps({"product": "p", "lanes": {"runtime": {
        "path": "runtime", "role": "owner", "job": "", "guide": "runtime/AGENTS.md", "repo": "", "ref": "",
        "workdir": "", "owns": [], "test": ""}}}))

    runtime_codeteam.cmd_status(t, None)

    assert capsys.readouterr().err.splitlines() == []


@pytest.mark.parametrize("dry_run, count", [(False, 1), (True, 0)], ids=["launch", "dry-run"])
def test_cmd_launch_zone_notice(runtime_codeteam, v55_zone_team, monkeypatch, tmp_path, capsys, dry_run, count):
    t, zone = v55_zone_team.team, v55_zone_team.zone
    (t.home / "launch").mkdir(parents=True)
    t.team_file.write_text(json.dumps({"product": "p", "lanes": {"runtime": {
        "path": "runtime", "role": "owner", "job": "", "guide": "runtime/AGENTS.md", "repo": "", "ref": "",
        "workdir": "", "owns": [], "test": ""}}}))
    t.sessions_file.write_text(json.dumps({"runtime": {"id": "11111111-2222-3333-4444-555555555555"}}))
    monkeypatch.setattr(runtime_codeteam, "WINDOWS_FILE", tmp_path / "windows.toml")

    runtime_codeteam.cmd_launch(t, SimpleNamespace(targets=["runtime"], here=False, dry_run=dry_run, resume=False))

    lines = [line for line in capsys.readouterr().err.splitlines() if str(zone) in line]
    assert len(lines) == count
    if count:
        assert str(v55_zone_team.root / "workcrews" / "runtime") in lines[0]
