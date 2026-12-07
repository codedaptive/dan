"""cmd_launch --resume for a v5.5 zone-folder lane whose zone folder is ready, on a real Team: the session starts in
the zone folder and resumes only a transcript Claude Code keyed to that folder."""
import json
import os
import re
import time
from types import SimpleNamespace

import pytest

SID = "11111111-2222-3333-4444-555555555555"
DISPLAY = "Coord-runtime"


def key(path):
    # Claude Code's project folder name: the launch folder's real path with every character that is not a letter or
    # digit turned into "-".
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(path))


@pytest.mark.parametrize("where,resumes,fresh", [
    ("zone", True, False),
    ("old", False, True),
    (None, False, False),
], ids=["under-zone-folder", "under-old-cwd-only", "nowhere"])
def test_cmd_launch_resumes_only_from_zone_folder(runtime_codeteam, v55_zone_team, monkeypatch, tmp_path, capsys,
                                                  where, resumes, fresh):
    t, zone = v55_zone_team.team, v55_zone_team.zone
    v55_zone_team.workspace(ours=True)
    (t.home / "launch").mkdir(parents=True)
    t.team_file.write_text(json.dumps({"product": "p", "lanes": {"runtime": {
        "path": "runtime", "role": "owner", "job": "", "guide": "runtime/AGENTS.md", "repo": "", "ref": "",
        "workdir": "", "owns": [], "test": ""}}}))
    t.sessions_file.write_text(json.dumps({"runtime": {"id": SID}}))
    folders = {"zone": key(zone), "old": key(v55_zone_team.root / "workcrews" / "runtime")}
    if where:
        transcript = v55_zone_team.home / ".claude" / "projects" / folders[where] / f"{SID}.jsonl"
        transcript.parent.mkdir(parents=True)
        transcript.write_text("{}\n")
    # Keeps the test off the machine's windows file: a missing one sends the session to its own Terminal window
    # (the stubbed `open`).
    monkeypatch.setattr(runtime_codeteam, "WINDOWS_FILE", tmp_path / "windows.toml")

    runtime_codeteam.cmd_launch(t, SimpleNamespace(targets=["runtime"], here=False, dry_run=False, resume=True))

    entry = json.loads(t.sessions_file.read_text())["runtime"]
    path = t.home / "launch" / "runtime.sh"
    script = path.read_text()
    lines = capsys.readouterr().out.splitlines()
    assert script.splitlines()[1].startswith(f"cd '{zone}' ||")
    # open_terminal starts `open` without waiting for it, and the stub's `>>` creates the log before its echo writes
    # the line, so wait until the log holds a complete line (ends with a newline), not only until it exists.
    deadline = time.monotonic() + 30
    while not (v55_zone_team.programs.exists() and v55_zone_team.programs.read_text().endswith("\n")) \
            and time.monotonic() < deadline:
        time.sleep(0.05)
    assert v55_zone_team.programs.read_text().splitlines() == [f"open -a Terminal {path}"]
    if resumes:
        assert entry == {"id": SID}
        assert f"--resume {SID}" in script
    elif fresh:
        assert entry["id"] != SID and entry["previous"] == [SID]
        assert f"--session-id {entry['id']}" in script and "/recover-from-compact" in script
        assert "--resume" not in script
        assert any(DISPLAY in line and str(zone) in line and "fresh" in line for line in lines)
    else:
        assert entry == {"id": SID}
        assert f"--session-id {SID}" in script and "Start your first task." in script
