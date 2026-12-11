"""RIT: real guard pretool and CLI walls_refusals join the shared lane_walls rule."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest


ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="repo integration group only",
)


def test_guard_pretool_and_push_up_agree_with_real_lane_walls() -> None:
    paths = ["A/item.py", "shared/A/item.py", "shared/whole/item.py", "B/item.py",
             "A/private/key", "teams/fixture.toml", "docs/reference/A_SPEC.md",
             "docs/reference/B_SPEC.md", "B/Cargo.lock"]
    expected = {
        "A": {"shared/whole/item.py": "whole", "B/item.py": "B",
              "A/private/key": "orchestrator", "teams/fixture.toml": "orchestrator",
              "docs/reference/B_SPEC.md": "B"},
        "whole": {"A/item.py": "A", "shared/A/item.py": "A", "B/item.py": "B",
                  "A/private/key": "orchestrator", "teams/fixture.toml": "orchestrator",
                  "docs/reference/A_SPEC.md": "A", "docs/reference/B_SPEC.md": "B"},
    }
    lanes = {"A": {"path": "A", "owns": ["shared/A"]},
             "B": {"path": "B"},
             "whole": {"path": ".", "owns": ["shared/whole"]}}
    # HOME/devlop makes these real protected paths, not the guard's free-path exemption.
    with tempfile.TemporaryDirectory(prefix="guard-walls-rit-", dir=ROOT) as folder:
        home = Path(folder) / "home"
        team = home / "devlop" / "team-fixture"
        (team / "team").mkdir(parents=True)
        team_file = team / "team" / "team.json"
        team_file.write_text(json.dumps({"lanes": lanes}))
        manifest = team / "fixture.toml"
        manifest.write_text('orchestrator_owns = ["A/private", "teams"]\n')
        env = {"PATH": os.environ.get("PATH", os.defpath), "HOME": str(home),
               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_TERMINAL_PROMPT": "0", "PYTHONDONTWRITEBYTECODE": "1"}
        script = '''import importlib.machinery, importlib.util, json, sys
loader = importlib.machinery.SourceFileLoader("ct_walls_rit", sys.argv[1])
ct = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(ct)
with open(sys.argv[2]) as stream:
    lanes = json.load(stream)["lanes"]
print(json.dumps(ct.walls_refusals(sys.argv[2], lanes, sys.argv[4],
                                 json.loads(sys.argv[5]), manifest=sys.argv[3])))
'''
        for lane in expected:
            repo = team / "workcrews" / lane / "fixture-exchange"
            repo.mkdir(parents=True)
            result = subprocess.run(["git", "init", "-q", str(repo)], env=env,
                                    capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            for rel in paths:
                (repo / rel).parent.mkdir(parents=True, exist_ok=True)
                (repo / rel).write_text("fixture\n")
            # Track the tops so a foreign path cannot pass as an untracked-root file.
            result = subprocess.run(["git", "add", "."], cwd=repo, env=env,
                                    capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            push = subprocess.run(
                [sys.executable, "-I", "-c", script, str(ROOT / "bin" / "codeteam"),
                 str(team_file), str(manifest), lane, json.dumps(paths)],
                cwd=repo, env=env, capture_output=True, text=True,
            )
            assert push.returncode == 0, push.stdout + push.stderr
            refusals = json.loads(push.stdout)
            assert refusals == [[rel, owner] for rel, owner in expected[lane].items()]
            guard_env = dict(env, CODETEAM_HOME=str(ROOT), CODETEAM_SESSION=lane,
                             CODETEAM_ZONE=lanes[lane]["path"], CODETEAM_SWT=str(repo),
                             CODETEAM_OWNS=":".join(lanes[lane]["owns"]),
                             CODETEAM_MANIFEST=str(manifest))
            for rel in paths:
                guard = subprocess.run(
                    [sys.executable, str(ROOT / "share" / "claude-hooks" / "zone-guard.py"),
                     "pretool"], cwd=repo, env=guard_env, capture_output=True, text=True,
                    input=json.dumps({"tool_name": "Write", "cwd": str(repo),
                                      "tool_input": {"file_path": str(repo / rel),
                                                     "content": "replacement\n"}}),
                )
                refused = rel in expected[lane]
                assert guard.returncode == (2 if refused else 0), (lane, rel, guard.stderr)
                assert bool(guard.returncode) == any(path == rel for path, _ in refusals)
                if refused:
                    assert "Zone guard:" in guard.stderr, (lane, rel, guard.stderr)
                assert (repo / rel).read_text() == "fixture\n"
        audit = home / ".claude" / "audit" / "hook-events.log"
        if audit.exists():
            assert "error_fail_open" not in audit.read_text()
        assert json.loads(team_file.read_text()) == {"lanes": lanes}
        assert not (team / "team" / "general.log").exists()
