"""Replay each recorded decision through the entry, with real files, Git indexes and config."""
import json
from pathlib import Path
import re
import subprocess
import time

import pytest

from dan.testing.hooks import decision_rows

ENTRY = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def materialize(tmp_path, setup, row):
    # Relocate absolute fixture roots even inside transcripts, TOML, commands and expected prose.
    text = re.sub(r"(?<![\w/.-])/(?:home|turn|nonexistent|dan)\b", lambda m: str(tmp_path) + m[0],
                  json.dumps([setup, row]))
    setup, row = json.loads(text)
    env = dict(PATH="/opt/homebrew/bin:/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1",
               GIT_ALLOW_PROTOCOL="file", CODETEAM_MANIFEST="")
    env.update(setup["env"])
    for key in ("folders", "files", "links", "tracked"):
        for name in setup[key]:
            assert Path(name).resolve().is_relative_to(tmp_path)
    for target in setup["links"].values():
        assert Path(target).resolve().is_relative_to(tmp_path)
    for folder in setup["folders"]:
        Path(folder).mkdir(parents=True, exist_ok=True)
    for path, contents in setup["files"].items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(contents)
    for path, target in setup["links"].items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).symlink_to(target)

    def git(repo, *args):
        subprocess.run(["git", "-C", repo, *args], env=env, check=True, capture_output=True, timeout=10)

    # Some brief and stop events have no checkout in their input. Give the process
    # a private repository without changing their absent worktree or manifest.
    for repo, tracked in (setup["tracked"] or {tmp_path / "repo": []}).items():
        Path(repo).mkdir(parents=True, exist_ok=True)
        git(repo, "init", "-q", "-b", "main")
        if tracked:
            git(repo, "add", "--", *tracked)
    cwd = row["event"].get("cwd") or next(iter(setup["tracked"]), tmp_path / "repo")
    assert Path(cwd).resolve().is_relative_to(tmp_path)
    for key, value in row.get("git_config", {}).items():
        git(cwd, "config", key, value)
    return env, cwd, row


@pytest.mark.parametrize("setup,row", [pytest.param(setup, row, id=name) for name, setup, row in decision_rows()])
def test_hook_decision(tmp_path, setup, row):
    env, cwd, row = materialize(tmp_path, setup, row)
    if row["mode"] == "context":
        record = Path(env["CODETEAM_SWT"]).parent / "ledger/ctx-state.json"
        previous = record.read_bytes() if record.exists() else None
    before = time.time()
    run = subprocess.run([ENTRY, row["mode"]], cwd=cwd, env=env, input=json.dumps(row["event"]),
                         capture_output=True, text=True, timeout=15)
    after = time.time()
    expected = {row["stdout"]}
    if row["mode"] == "context":
        state = json.loads(record.read_bytes())
        if previous is not None:
            assert record.read_bytes() == previous
        else:
            assert before <= state["prompted"] <= after
            assert state == dict(session=row["event"]["session_id"], prompted=state["prompted"], at=150000)
            clocks = {time.strftime("%H:%M", time.localtime(t)) for t in (before, after)}
            expected = {row["stdout"].replace("{clock}", hhmm) for hhmm in clocks}
    assert (run.returncode, run.stderr) == (row["exit"], row["stderr"])
    assert run.stdout in expected
    audit = Path(env["HOME"]) / ".claude/audit/hook-events.log"
    if audit.exists():
        assert "error_fail_open" not in audit.read_text()
