import importlib.util
import json
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[2] / "share" / "claude-hooks" / "zone-guard.py"


@pytest.fixture
def guard_and_folders(tmp_path, monkeypatch):
    team = tmp_path / "team"
    folder = team / "wo" / "zone" / "request-one"
    (folder / ".jj").mkdir(parents=True)
    record = team / "land" / "wo" / "request-one.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"tree": str(folder), "workspace": "request-one", "bookmark": "zone/zone"}))
    monkeypatch.setenv("CODETEAM_SWT", str(team / "workcrews" / "zone" / "swt"))
    monkeypatch.setenv("CODETEAM_SESSION", "zone")
    monkeypatch.setenv("CODETEAM_ZONE", "zone")
    monkeypatch.setenv("CODETEAM_HOME", str(tmp_path / "codeteam"))
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.delenv("CODETEAM_OWNS", raising=False)
    monkeypatch.syspath_prepend(str(HOOK.parent))
    spec = importlib.util.spec_from_file_location("zone_guard_pretool_absorb", HOOK)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    monkeypatch.setattr(guard, "LOG", tmp_path / "hook-events.log")
    return guard, team, folder


def test_pretool_bare_absorb_prints_jj_refusal(guard_and_folders, capsys):
    guard, team, folder = guard_and_folders
    with pytest.raises(SystemExit) as exited:
        guard.mode_pretool({"tool_name": "Bash", "tool_input": {"command": "jj absorb"}, "cwd": str(folder)})
    stderr = capsys.readouterr().err
    refusal = guard.absorb_refusal(["absorb"], str(folder), str(team), "zone", guard.JJ_VALUE_OPTIONS)
    assert exited.value.code == 2
    assert stderr == "Zone guard: " + refusal + "\n"
    assert stderr == (
        f"Zone guard: jj absorb in request folder `{folder}` absorbs only into this request's own commits: "
        "run `jj absorb --into 'zone/zone..@'` (S-21); it was given no --into\n"
    )
    assert stderr.startswith("Zone guard: jj absorb in request folder")
    assert "jj absorb --into 'zone/zone..@'" in stderr
    assert "JJ:" not in stderr
    assert "another lane's folder" not in stderr


def test_pretool_exact_absorb_into_is_allowed(guard_and_folders, capsys):
    guard, _, folder = guard_and_folders
    try:
        result = guard.mode_pretool({
            "tool_name": "Bash",
            "tool_input": {"command": "jj absorb --into 'zone/zone..@'"},
            "cwd": str(folder),
        })
    except SystemExit as exited:
        assert exited.code == 0
    else:
        assert result is None
    assert capsys.readouterr().err == ""
