"""Dropping a finding withdraws its queued fix-forward requests."""
import importlib
import json
import shlex
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_finding_drop")


def test_finding_drop_withdraws_only_its_fix_forward_messages(tmp_path, monkeypatch):
    manifest = tmp_path / "scratch.toml"
    manifest.write_text(f"repo = {json.dumps(str(tmp_path))}\nworktree_root = {json.dumps(str(tmp_path))}\n")
    team = cl.Team(manifest)
    team.cfg["notify"] = "printf '2026-11-23 06:28 | #%s | codeteam | REQUEST lane -> lane | %s\\n' {to} {text}"
    team.cfg["withdraw"] = "echo withdraw {manifest} {ids} --note {note}"
    commands = []

    def spawn(cmd, env=None):
        commands.append(cmd)
        return subprocess.run(cmd, shell=True, env=env, check=True)

    monkeypatch.setattr(cl, "spawn", spawn)
    findings = team.dir / "findings"
    findings.mkdir()
    record = findings / "X.json"
    record.write_text(json.dumps([{"id": "X#1", "state": "open"}, {"id": "X#10", "state": "open"}]))

    team.notify("42", "REQUEST", "FIX-FORWARD X#1 | zone land")
    team.notify("43", "REQUEST", "FIX-FORWARD X#10 | zone land")
    team.notify("44,45", "REQUEST", "FIX-FORWARD X#1 | zone land")
    cl.cmd_finding_drop(team, SimpleNamespace(id="X#1", reason="withdrawn"))

    assert [(item["id"], item["state"]) for item in json.loads(record.read_text())] == [
        ("X#1", "dropped"), ("X#10", "open")
    ]
    withdrawals = [shlex.split(cmd) for cmd in commands if cmd.startswith("echo withdraw ")]
    assert len(withdrawals) == 1
    assert withdrawals[0][:3] == ["echo", "withdraw", str(manifest)]
    assert sorted(withdrawals[0][3:6]) == ["42", "44", "45"]
    assert len(withdrawals[0]) == 8 and withdrawals[0][6] == "--note" and withdrawals[0][7]
    sent = (team.dir / "fix-forward-sent.log").read_text()
    assert "#42 | codeteam | REQUEST lane -> lane | FIX-FORWARD X#1 |" in sent
    assert "#43 | codeteam | REQUEST lane -> lane | FIX-FORWARD X#10 |" in sent
    assert "#44,45 | codeteam | REQUEST lane -> lane | FIX-FORWARD X#1 |" in sent


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
