"""Stage 5 rechecks real landings and findings; only cross-zone notification is mocked."""

import importlib
import json
import os
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def recheck(tmp_path, monkeypatch, request):
    cl = setup.land_module(monkeypatch, tmp_path, "land_recheck_real")
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    (repo / "step.sh").write_text(
        '#!/bin/sh\n'
        'case "$(cat "src/$1/mode")" in\n'
        '  refusal) echo "tool-check: REFUSED: the check could not run: cctao is not on PATH"; exit 1 ;;\n'
        '  real) echo "FAILED test_b"; exit 1 ;;\n'
        '  pass) echo pass ;;\n'
        '  skipped) echo "no check to run"; exit 8 ;;\n'
        'esac\n'
    )
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
        f'[env]\nTMPDIR = "{tmp_path}"\n'
        '[land]\ncheck = "true"\ntest = "sh ./step.sh {zone}"\ngates = ""\n'
        'orchestrator = "Orchestrator"\nv55 = true\n'
        '[land.review_after]\nenabled = false\n'
        + ''.join(f'[[lanes]]\nname = "{z}"\npath = "src/{z}"\n' for z in ("a", "b", "c"))
    )
    team = cl.Team(manifest)
    team.notify = Mock()
    (team.dir / "findings").mkdir()
    rows = []
    for zone, mode in zip(("a", "b", "c"), request.param):
        folder = repo / "src" / zone
        folder.mkdir(parents=True)
        (folder / "mode").write_text(mode)
        setup.git_out(repo, "add", ".")
        setup.git_out(repo, "commit", "-qm", f"land {zone}")
        commit = setup.git_out(repo, "rev-parse", "HEAD")
        row = {"time": "landed", "M": commit, "wo": zone, "zones": [zone], "overlapping": [f"prior-{zone}"]}
        rows.append(row)
        (team.dir / "wo" / f"{zone}.landed.json").write_text(json.dumps({"wo": zone, "zone": zone}))
    (team.dir / "recheck.jsonl").write_text(''.join(json.dumps(row) + '\n' for row in rows))
    steps = cl.recheck_steps(team, repo, ["a", "b", "c"])
    assert all("zone-tool" not in cmd and "zone-test-one" not in cmd for group in steps for _, cmd in group)
    assert len(steps[1]) == 3
    assert cl.recheck_ready(team) == rows
    return cl, team, rows


@pytest.mark.parametrize(
    "recheck, existing, expected",
    [
        (("refusal", "refusal", "refusal"), False, "open"),
        (("refusal", "refusal", "skipped"), False, "open"),
        (("pass", "pass", "pass"), True, "closed"),
        (("refusal", "real", "pass"), True, "mixed"),
    ],
    ids=["refusals_open_one_orc_finding", "refusals_and_skipped_open_one_batch", "passing_closes_batch_finding",
         "still_refused_keeps_batch_open"],
    indirect=["recheck"],
)
def test_recheck_one_could_not_run(recheck, existing, expected):
    cl, team, rows = recheck
    M = rows[-1]["M"]
    if existing:
        cl.save_findings(team, "existing", [{"id": "existing#1", "state": "open", "by": "recheck",
                    "kind": "test", "test": "compile batch (the check could not run: cctao is not on PATH)",
                    "Ms": ["old"]}])
    result = cl.recheck_one(team, rows)
    findings = list(cl.all_findings(team))
    assert all(row.get("done") == result["time"] for row in cl.read_recheck(team))
    if expected == "open":
        assert len(findings) == 1
        finding = findings[0]
        assert finding["zone"] == "orc"
        assert finding["state"] == "open" and finding["kind"] == "test"
        assert "the check could not run: cctao is not on PATH" in finding["test"]
        assert "the check could not run: cctao is not on PATH" in finding["where"]
        assert finding["Ms"] == [M]
        team.notify.assert_called_once()
        recipient, kind, text = team.notify.call_args.args
        assert recipient == "Orchestrator" and kind == "REQUEST"
        assert text.startswith("FIX-FORWARD ") and "cctao is not on PATH" in text
        assert "--fixes" not in text and "Route as a work order" not in text
    elif expected == "mixed":
        [batch] = [finding for finding in findings if finding["id"] == "existing#1"]
        assert batch["state"] == "open" and not batch.get("closed")
        [text] = [call.args[2] for call in team.notify.call_args_list if "test tests a (src/a)" in call.args[2]]
        assert "--fixes" not in text and "Route as a work order" not in text
    else:
        assert len(findings) == 1
        assert findings[0]["state"] == "closed" and findings[0]["closed"]
        assert findings[0]["closed_at"] == M
        assert findings[0]["reason"] == f"no longer refused at M {M[:10]}"
        team.notify.assert_not_called()


def test_keep_recheck_logs_skipped(tmp_path, monkeypatch):
    cl = setup.land_module(monkeypatch, tmp_path, "land_skipped_logs")
    team = type("Team", (), {"dir": tmp_path})()
    results = [{"name": "skip", "outcome": "SKIPPED", "seconds": 1, "text": "FAILED test_x"}]
    cl.keep_recheck_logs(team, "f" * 40, results)
    assert results == [{"name": "skip", "outcome": "SKIPPED", "seconds": 1}]
    assert not list(tmp_path.glob("recheck-logs/*.log"))


@pytest.mark.parametrize("recheck", [("pass", "pass", "pass")], indirect=True)
def test_apply_recheck_findings_passing_marker_closes_batch(recheck):
    """recheck_one hands apply_recheck_findings no tail for a passing step (integration_result), so this calls it
    with the rows directly: a pass row whose tail ends with the could-not-run marker does not keep the batch open."""
    cl, team, rows = recheck
    M = rows[-1]["M"]
    cl.save_findings(team, "existing", [{"id": "existing#1", "state": "open", "by": "recheck", "kind": "test",
                                         "test": "compile batch (the check could not run: cctao is not on PATH)",
                                         "Ms": ["old"]}])
    tests = [{"name": "tests a (src/a)", "result": "pass",
              "tail": ["expected refusal", "tool-check: REFUSED: the check could not run: cctao is not on PATH"]},
             {"name": "tests b (src/b)", "result": "pass"}]
    cl.apply_recheck_findings(team, {"M": M}, lambda test: ({"wo": "a"}, {"wo": "a", "zone": "a"}), tests, "now")
    [batch] = list(cl.all_findings(team))
    assert batch["state"] == "closed" and batch["closed_at"] == M
    assert batch["reason"] == f"no longer refused at M {M[:10]}"
    team.notify.assert_not_called()
