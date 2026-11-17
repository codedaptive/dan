"""RIT: cli and zone link_team_skills agree on tracked skills and Git visibility.

Retire this test when both entry points use one shared helper.
"""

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

_CALL_LINK_TEAM_SKILLS = '''import importlib.machinery, importlib.util, json, sys, tomllib
from pathlib import Path
loader = importlib.machinery.SourceFileLoader("skills_rit", sys.argv[1])
module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(module)
with open(sys.argv[2], "rb") as stream:
    team = tomllib.load(stream)
repo = Path(team["repo"])
skills = Path(team["worktree_root"]) / "team" / "claude" / "skills"
# Direct helper calls never enter wo-cut or seed an index; the fixture also disables seeding.
first = module.link_team_skills(repo, skills)
repeat = module.link_team_skills(repo, skills)
print(json.dumps({"first": first, "repeat": repeat}))
'''


def _git(repo: Path, env: dict[str, str], *args: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], env=env,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


@pytest.mark.parametrize("policy,expected_linked,expected_refused", [
    ("*\n!skills/\nskills/*\n!skills/up1/\n!skills/up1/**\n",
     ["refocus", "zone-tests"], []),
    ("*\n!skills/\n!skills/**\n", [], ["refocus", "zone-tests"]),
], ids=["ignored-team-links", "repo-unignores-team-links"])
def test_cli_and_land_link_team_skills_match_expected(
    policy: str, expected_linked: list[str], expected_refused: list[str],
) -> None:
    with tempfile.TemporaryDirectory(prefix="team-skills-rit-", dir=ROOT) as folder:
        team = Path(folder)
        repo = team / "repo"
        installed = repo / ".claude" / "skills"
        (installed / "up1").mkdir(parents=True)
        (installed / "up1" / "SKILL.md").write_text("upstream\n")
        (repo / ".claude" / ".gitignore").write_text(policy)
        skills = team / "team" / "claude" / "skills"
        for name in ("up1", "refocus", "zone-tests", ".private"):
            (skills / name).mkdir(parents=True)
            (skills / name / "SKILL.md").write_text(name + "\n")
        (skills / "not-a-skill").write_text("not a directory\n")
        manifest = team / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{team}"\n'
                            '[land]\nseed_index = false\n')
        (team / "home").mkdir()
        env = {"PATH": os.environ.get("PATH", os.defpath), "HOME": str(team / "home"),
               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_TERMINAL_PROMPT": "0", "SSH_AUTH_SOCK": str(team / "unused-socket")}
        _git(repo, env, "init", "-q", "-b", "main", "--template=")
        _git(repo, env, "add", "-f", ".claude/.gitignore", ".claude/skills/up1/SKILL.md")
        _git(repo, env, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "fixture")
        exclude = repo / ".git" / "info" / "exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text("# fixture exclusions\n")
        expected_links = {"refocus": skills / "refocus", "zone-tests": skills / "zone-tests"}
        for entry_point in ("codeteam", "codeteam-land"):
            # Each implementation starts from the same fixture, not the other's installed links.
            for path in installed.iterdir():
                if path.is_symlink():
                    path.unlink()
            exclude.write_text("# fixture exclusions\n")
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-c", _CALL_LINK_TEAM_SKILLS,
                 str(ROOT / "bin" / entry_point), str(manifest)],
                cwd=team, env=env, capture_output=True, text=True, timeout=120,
            )
            assert result.returncode == 0, (entry_point, result.stdout, result.stderr)
            assert json.loads(result.stdout) == {
                "first": [expected_linked, expected_refused], "repeat": [[], expected_refused],
            }, entry_point
            links = {path.name: path.readlink() for path in installed.iterdir() if path.is_symlink()}
            assert links == (expected_links if expected_linked else {}), entry_point
            assert sorted(path.name for path in installed.iterdir()) == sorted(["up1", *expected_linked])
            assert not (installed / "up1").is_symlink(), entry_point
            assert (installed / "up1" / "SKILL.md").read_text() == "upstream\n", entry_point
            assert _git(repo, env, "status", "--porcelain", "--untracked-files=all") == "", entry_point
            assert _git(repo, env, "add", "-A", "--dry-run") == "", entry_point
            assert exclude.read_text().splitlines() == [
                "# fixture exclusions", "# codeteam: team skills linked into a tracked .claude/skills",
                "/.claude/skills/refocus", "/.claude/skills/up1", "/.claude/skills/zone-tests",
            ], entry_point
