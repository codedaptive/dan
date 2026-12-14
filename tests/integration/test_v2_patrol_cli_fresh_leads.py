"""Repository integration tests joining real v2 patrol.findings/cache-reset and CLI bin/codeteam _someone_inside live-CWD/lsof units."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'v2'))
from codeteam2 import patrol  # noqa: E402
from codeteam2.program import v1  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def patrol_team(tmp_path):
    root = tmp_path.resolve()
    tree = root / "B"
    tree.mkdir()
    subprocess.run(["git", "init", "-q", str(tree)], check=True)
    (tree / "work.txt").write_text("work\n")
    subprocess.run(["git", "-C", str(tree), "add", "work.txt"], check=True)
    subprocess.run(["git", "-C", str(tree), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "maintenance.auto=false", "commit", "-qm", "work"], check=True)
    wo = root / "land" / "wo"
    wo.mkdir(parents=True)
    for name in ("A", "B"):
        (wo / f"{name}.json").write_text(json.dumps({"wo": name, "zone": "z", "tree": str(tree)}))
    ledger = root / "ledger"
    ledger.mkdir()
    (ledger / ".ledger.md").write_text("A · waits for B · -\n")
    t = SimpleNamespace(root=root, home=root / "team", repo=root, m={}, lab=False, ledger=lambda lane: ledger)
    team = SimpleNamespace(t=t, dir=root, manifest=root / "team.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    with mock.patch.object(v1, "landing", return_value=True), \
            mock.patch.object(v1, "lane_ledger_dir", return_value=ledger), \
            mock.patch.object(v1, "branch_leftovers", return_value=([], [], [], 0, 0, 0, [])), \
            mock.patch.object(patrol, "running_lands", return_value=set()):
        yield team, store, tree, time.time() + 5 * 3600


def test_patrol_fresh_leads_reports_after_lead_leaves(patrol_team):
    team, store, tree, now = patrol_team
    lead = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=tree)
    try:
        first = patrol.findings(team, {}, {}, store, now)
        assert not any("STALLED WAIT on B" in line for line in first), first
        lead.terminate()
        lead.wait()
        second = patrol.findings(team, {}, {}, store, now)
        assert any("STALLED WAIT on B" in line for line in second), second
    finally:
        if lead.poll() is None:
            lead.kill()
        lead.wait()


def test_patrol_fresh_leads_clears_after_lead_arrives(patrol_team):
    team, store, tree, now = patrol_team
    first = patrol.findings(team, {}, {}, store, now)
    assert any("STALLED WAIT on B" in line for line in first), first
    lead = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=tree)
    try:
        second = patrol.findings(team, {}, {}, store, now)
        assert not any("STALLED WAIT on B" in line for line in second), second
    finally:
        if lead.poll() is None:
            lead.kill()
        lead.wait()
