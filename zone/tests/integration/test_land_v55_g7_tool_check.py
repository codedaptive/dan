"""The check slot reaches the real tool-check command during G7."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration group only")
_spec = importlib.util.spec_from_file_location("g7_batch_fixture", ROOT / "zone/tests/integration/test_land_v55_batch.py")
_batch = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_batch)
batch = _batch.batch


def test_g7_tool_check_records_security_and_returns_quality_squash(batch, tmp_path, monkeypatch, capsys):
    cl, team, box, manifest, changes = batch
    for change in changes[1:]:
        (team.dir / "approvals" / f"{change.change_id}.json").unlink()
    home = tmp_path / "home"
    fake = home / ".cargo/bin/tm"
    fake.parent.mkdir(parents=True)
    marker = tmp_path / "tm-marker"
    report = tmp_path / "tm-report"
    code = tmp_path / "tm-code"
    fake.write_text(f'#!/bin/sh\necho fake >> "{marker}"\ncat "{report}"\nexit "$(cat "{code}")"\n')
    fake.chmod(0o755)
    monkeypatch.setenv("HOME", str(home))
    command = f"{sys.executable} {ROOT}/bin/codeteam-land {manifest} tool-check"
    manifest.write_text(manifest.read_text() + f'\n[env]\nZONE_CHECK_CMD = {json.dumps(command)}\n')
    team.m.setdefault("env", {})["ZONE_CHECK_CMD"] = command
    team.m["land"]["seed_index"] = False
    team.m["land"]["notify"] = "true"
    text = manifest.read_text()
    # The batch fixture may already write seed_index; a TOML table takes each key once.
    land = 'notify = "true"' if "seed_index = false" in text else 'seed_index = false\nnotify = "true"'
    text = text.replace("v55 = true", f"v55 = true\n{land}")
    manifest.write_text(text)
    capsys.readouterr()
    assert _batch.invoke(cl, manifest, "land-change") == 0
    record = json.loads((team.dir / "v55-landing.json").read_text())
    assert record["g7"] and record["g7"][0]["step"].startswith("compile app")
    step = record["g7"][0]["command"]
    folder = team.root / cl.INTEGRATION_FOLDER
    finding = {"rule": "secret2_x", "kind": "security", "severity": "error", "path": "app/value.py", "line": 3, "what": "leak"}
    report.write_text(json.dumps({"exit": 4, "findings": [finding]}))
    code.write_text("4")
    result = subprocess.run(step, shell=True, cwd=folder, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stdout + result.stderr
    assert marker.read_text().splitlines() == ["fake"]
    rows = json.loads((team.dir / "findings" / f"{changes[0].change_id}.json").read_text())
    assert any(row["by"] == "Temperare" and row["kind"] == "security" and row["state"] == "open" for row in rows)
    finding.update(rule="style_x", kind="quality", line=7, what="bad")
    report.write_text(json.dumps({"exit": 1, "findings": [finding]}))
    code.write_text("1")
    (folder / "app/value.py").write_text("VALUE = 'app changed again'\n")
    result = subprocess.run(step, shell=True, cwd=folder, capture_output=True, text=True, timeout=300)
    assert result.returncode != 0
    assert marker.read_text().splitlines() == ["fake", "fake"]
    line = "app/value.py:7 Reason: style_x bad (quality)"
    assert line in result.stdout.splitlines()
    team.notify.reset_mock()
    assert _batch.invoke(cl, manifest, "land-verdict", "fail", "--failure", line) == 0
    assert not (team.dir / "v55-landing.json").exists()
    requests = [call.args for call in team.notify.call_args_list if call.args[1] == "REQUEST"]
    assert any(args[0] == "Coord-app" and line in args[2] for args in requests)
