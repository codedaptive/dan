"""Landing program wiring and the real and in-memory work-order contract."""
import json
import shlex
from unittest.mock import Mock, patch

import pytest

from dan.fakes.team import RequestTeam
from dan.program.landing import open_landing
from dan.testing.landing_folders import folder_case
from entry_team import ROOT

pytestmark = pytest.mark.program


@pytest.fixture
def entry(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/test")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    return open_landing(ROOT / "bin")


def test_g4_replay_and_commit(entry, tmp_path):
    entry.history.commit_files = Mock(return_value="committed")
    path = "validation/jin/new.json"
    assert entry.commit_receipts(tmp_path, "G4", {path: b"new"}) == "committed"
    assert (tmp_path / path).read_bytes() == b"new"
    entry.history.commit_files.assert_called_once_with(tmp_path, [path], "receipts: G4")


def test_join_paused_output(entry, capsys):
    flow = entry.history
    flow.codeteam_ccwuji = Mock(return_value={"outcome": "paused", "paused": {"files": ["shared.txt"]}})
    error = flow.JjError("refused")
    error.answer = {"outcome": "zone-paused", "paused_folder": "/x/zwt/b"}
    with pytest.raises(SystemExit) as exc:
        entry.exit_on_paused("join wo1", error)
    assert exc.value.code == 2
    assert capsys.readouterr().out.splitlines() == [
        "join wo1: zone paused in /x/zwt/b: its replay onto origin conflicted; next: ccwuji resolve there, then run this again",
        "  shared.txt",
    ]


def test_landing_team_contract(entry, tmp_path, capsys):
    root = tmp_path.resolve()
    manifest = root / "team.toml"
    manifest.write_text(f'''repo = "{root}/repo"
worktree_root = "{root}"
[land]
enabled = true
notify = "send {{to}} {{kind}} {{text}}"
''')
    real = entry.team(manifest)
    ports = folder_case()
    memory = RequestTeam(ports, root)
    memory.m = real.m
    sent = []
    def capture(_ports, command):
        verb, *args = shlex.split(command)
        assert verb == "send"
        sent.append(tuple(args))

    with patch("dan.landing.shared.records.spawn", capture):
        for team, files, messages in [(real, entry.files, sent),
                                      (memory, ports.files, memory.notifications)]:
            assert team.v55 and team.integration == "integration"
            assert team.cfg["enabled"] is True
            assert team.c("absent", 7) == 7
            path = root / "land/wo/ticket.json"
            assert team.wo_file("ticket") == path
            for value in (1, 2):
                row = {"wo": "ticket", "seq": value}
                team.save_wo(row)
                assert files.read_text(path) == json.dumps(row, indent=1) + "\n"
                assert team.wo("ticket") == row
                team.log(row)
            assert [json.loads(line)["seq"] for line in files.read_text(root / "land/landed.log").splitlines()] == [1, 2]
            team.notify("builder", "READY", "it's waiting")
            assert messages == [("builder", "READY", "it's waiting")]
            try:
                team.wo("missing")
            except SystemExit as exc:
                assert exc.code == 5
            else:
                raise AssertionError("missing work order accepted")
    assert capsys.readouterr().err.splitlines() == ["unknown work order missing"] * 2
