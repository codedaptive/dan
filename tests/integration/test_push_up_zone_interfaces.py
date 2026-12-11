"""RITs joining CLI push-up/walls to real lane_walls and TF1 zone-tool records."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="repo integration group only",
)


def _run(case, *args, cwd=None):
    return subprocess.run(
        list(map(str, args)), cwd=cwd or case.repo, env=case.env,
        capture_output=True, text=True,
    )


def _git(case, *args):
    result = _run(case, "git", *args)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.strip()


def _commit(case, path, text):
    (case.repo / path).parent.mkdir(parents=True, exist_ok=True)
    (case.repo / path).write_text(text)
    _git(case, "add", path)
    _git(case, "commit", "-qm", "interface change")


def _push(case, untested=""):
    args = [ROOT / "bin" / "codeteam", "push-up", case.manifest,
            "A", "-f", "retired", "-m", "interface change"]
    if untested:
        args.extend(["--untested", untested])
    return _run(case, *args)


@pytest.fixture
def case():
    with tempfile.TemporaryDirectory(prefix="push-up-rit-", dir=ROOT) as folder:
        root = Path(folder)
        home = root / "home"
        home.mkdir()
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("CODETEAM_", "HERDR_", "GIT_", "ZONE_", "PYTHON"))
               and k != "SSH_AUTH_SOCK"}
        env.update(HOME=str(home), TMPDIR=str(root), GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="RIT",
                   GIT_AUTHOR_EMAIL="rit@example.invalid", GIT_COMMITTER_NAME="RIT",
                   GIT_COMMITTER_EMAIL="rit@example.invalid", PYTHONDONTWRITEBYTECODE="1")
        team = root / "team-root"
        repo = team / "workcrews" / "A" / "fixture-exchange-A"
        repo.mkdir(parents=True)
        manifest = root / "team.toml"
        manifest.write_text(
            f'product = "fixture"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
            f'worktree_root = {json.dumps(str(team))}\nrepo_name = "fixture"\n'
            'local_only = true\npush_needs_record = true\n'
            'orchestrator_owns = ["A/private", "teams"]\n'
        )
        team_json = team / "team" / "team.json"
        team_json.parent.mkdir()
        team_json.write_text(json.dumps({
            "lanes": {"A": {"path": "A", "owns": ["shared/A"]},
                      "B": {"path": "B"}, "whole": {"path": "."}},
            # A completed feature stops a green TF1 check before publication or sweeps.
            "features": {"retired": {"state": "integration"}},
        }))
        case = SimpleNamespace(repo=repo, manifest=manifest, team_json=team_json, env=env)
        _git(case, "init", "-q", "-b", "lane/A")
        (repo / ".gitignore").write_text(".test-record*\n")
        _commit(case, "A/x", "base\n")
        _git(case, "add", ".gitignore")
        _git(case, "commit", "-qm", "ignore disposable test records")
        _git(case, "branch", "exchange")
        original_team = team_json.read_bytes()
        yield case
        assert team_json.read_bytes() == original_team
        assert not list(team.rglob("channel.log")), "refusal posted a lane message"
        assert not list(team.rglob("general.log")), "refusal posted a team message"


def test_push_up_joins_git_changed_paths_to_real_lane_walls(case):
    _commit(case, "B/foreign", "must not land\n")
    before = _git(case, "show-ref")
    result = _push(case, untested="no tests for this fixture change")
    assert result.returncode != 0
    assert "push-up refused: lane A changes paths outside its walls" in result.stderr
    assert "B/foreign: B" in result.stderr
    assert "Nothing was pushed" in result.stderr
    assert _git(case, "show-ref") == before
    assert _git(case, "status", "--porcelain") == ""


def test_cli_walls_joins_team_and_manifest_to_real_lane_walls(case):
    script = '''import importlib.machinery, importlib.util, json, sys
loader = importlib.machinery.SourceFileLoader("ct_rit", sys.argv[1])
ct = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(ct)
lanes = json.load(open(sys.argv[2]))["lanes"]
paths = json.loads(sys.argv[4])
print(json.dumps([ct.walls_refusals(sys.argv[2], lanes, lane, paths,
                                  manifest=sys.argv[3]) for lane in ("A", "whole")]))
'''
    paths = ["A/x", "shared/A/new", "B/x", "a/x", "A/private/key",
             "docs/reference/A_SPEC.md", "docs/reference/B_SPEC.md",
             "B/Cargo.lock", "teams/fixture.toml"]
    result = _run(case, sys.executable, "-c", script, ROOT / "bin" / "codeteam",
                  case.team_json, case.manifest, json.dumps(paths))
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == [
        [["B/x", "B"], ["a/x", "A"], ["A/private/key", "orchestrator"],
         ["docs/reference/B_SPEC.md", "B"], ["teams/fixture.toml", "orchestrator"]],
        [["A/x", "A"], ["shared/A/new", "A"], ["B/x", "B"], ["a/x", "A"],
         ["A/private/key", "orchestrator"], ["docs/reference/A_SPEC.md", "A"],
         ["docs/reference/B_SPEC.md", "B"], ["teams/fixture.toml", "orchestrator"]],
    ]


def test_push_up_tf1_joins_real_zone_tool_records_to_exact_git_tree(case):
    _commit(case, "A/x", "tree needing a record\n")
    before = _git(case, "show-ref")
    result = _push(case)
    assert result.returncode != 0
    assert "push-up refused: not covered: no test record matches this exact code" in result.stderr

    result = _run(case, ROOT / "bin" / "zone-tool", "test", "--key", "interface", "--", "false")
    assert result.returncode == 1, result.stdout + result.stderr
    result = _push(case)
    assert result.returncode != 0
    assert "push-up refused: not covered: on this exact code, interface (FAIL)" in result.stderr

    result = _run(case, ROOT / "bin" / "zone-tool", "test", "--key", "interface", "--", "true")
    assert result.returncode == 0, result.stdout + result.stderr
    result = _push(case)
    assert result.returncode != 0
    assert "feature retired has moved on to integration" in result.stderr
    assert "push-up refused" not in result.stderr
    assert _git(case, "show-ref") == before

    _commit(case, "A/x", "different tree invalidates the PASS\n")
    before = _git(case, "show-ref")
    result = _push(case)
    assert result.returncode != 0
    assert "push-up refused: not covered: no test record matches this exact code" in result.stderr
    assert "older record(s)" in result.stderr
    assert _git(case, "show-ref") == before
    assert _git(case, "status", "--porcelain") == ""
