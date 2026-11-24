"""The setup the land tests in this folder share: load_entry and team, bound from tests/unit/land-v55-setup.py, which
holds their one copy; environment and isolated_env, a child's environment with HOME and the build queue in a test
folder; COMMITTER, git's author and committer for a HOME with no .gitconfig; git and git_out, a git command in a
repository; land_module, bin/codeteam-land loaded for one pytest test; promote_repo, the promotion-intent repo and
team; run_ok, a command that must exit 0; and cut_request, a seeded repo, its manifest and a request cut by wo-cut.

A test file gets it with `setup = importlib.import_module("land-v55-setup")`: this folder is first on sys.path both as
`python3 FILE` and under pytest's prepend import mode. The runners also run this file as a script, so importing it
only defines names. It holds no state, since sys.modules keeps one copy for every file of a run. tests/unit's
land-v54.py, land-v55-refused-publish.py, land-v55-send-back.py and land-v55-zit-passes.py, which tests here run,
import this module under that name for load_entry.
"""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock

# By path under its own name: that file is also land-v55-setup, so importing the name would return this module.
_unit_loader = importlib.machinery.SourceFileLoader(
    "land_v55_unit_setup", str(Path(__file__).resolve().parents[3] / "tests" / "unit" / "land-v55-setup.py"))
_unit = importlib.util.module_from_spec(importlib.util.spec_from_loader(_unit_loader.name, _unit_loader))
_unit_loader.exec_module(_unit)
LAND, load_entry, team, tm_folders = _unit.LAND, _unit.load_entry, _unit.team, _unit.tm_folders
COMMITTER = MappingProxyType({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                              "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def environment(home: Path, **extra: str) -> dict[str, str]:
    """os.environ without CODETEAM_, HERDR_ and GIT_ names, with HOME at home, no system or global git config, the
    build queue beside home, and extra."""
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"), **extra)
    return env


def isolated_env(home):
    """environment(home) with no extra, and without GROUP as well."""
    env = {key: value for key, value in os.environ.items()
           if key != "GROUP" and not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str, check: bool = True, env=None) -> subprocess.CompletedProcess:
    """git args in repo, its output captured as text; check raises on a failure; env None inherits os.environ."""
    return subprocess.run(["git", *args], cwd=repo, check=check, env=env, capture_output=True, text=True)


def land_module(monkeypatch, tmp_path, name):
    """A new bin/codeteam-land module named name for one test, through monkeypatch: GIT_, JJ_, CODETEAM_ and HERDR_
    names gone from os.environ, the ssh socket and build queue in tmp_path, no global or system git config, no git
    prompt, and the module in sys.modules until the test ends."""
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    loader = importlib.machinery.SourceFileLoader(name, str(LAND))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    monkeypatch.setitem(sys.modules, name, module)
    loader.exec_module(module)
    return module


def git_out(repo, *args):
    """git args in repo as author t <t@t>, raising on a failure; its output, stripped."""
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def promote_repo(cl, root, divergent, fresh=False):
    """A repo and cl.Team under root at a promotion of landing C to H: (team, promote.json path, C, old, H)."""
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n[land]\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "commit", "-q", "--allow-empty", "-m", "base0")
    git_out(repo, "branch", "integration")
    if divergent:
        git_out(repo, "checkout", "-q", "integration")
        git_out(repo, "commit", "-q", "--allow-empty", "-m", "Bob commit")
        git_out(repo, "checkout", "-q", "main")
    old = git_out(repo, "rev-parse", "integration")
    if fresh:
        base = git_out(repo, "rev-parse", "main")
        C = git_out(repo, "commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "landing C")
        git_out(repo, "branch", "landing", C)
        (team.dir / "validation-results.jsonl").write_text(json.dumps({"commit": C, "result": "pass", "tests": []}) + "\n")
    else:
        git_out(repo, "commit", "-q", "--allow-empty", "-m", "landing C")
        C = git_out(repo, "rev-parse", "main")
    H = git_out(repo, "commit-tree", f"{C}^{{tree}}", "-p", C, "-m", "landing H")
    path = team.dir / "promote.json"
    if not fresh:
        path.write_text(json.dumps({"C": C, "old_integration": old, "time": "t"}))
    return team, path, C, old, H


def run_ok(args, cwd: Path, env: dict) -> str:
    """args run in cwd with env, asserted to exit 0 (the message carries their output); stdout, stripped."""
    result = subprocess.run([str(arg) for arg in args], cwd=cwd, env=env, capture_output=True, text=True)
    assert result.returncode == 0, f"{args}: {result.stdout}\n{result.stderr}"
    return result.stdout.strip()


def g7_check_folders_repo(tmp_path, zones, slot):
    """A small git repo and manifest for G7 folder selection, with real package and check configuration."""
    repo = tmp_path / "repo"
    repo.mkdir()
    for folder in {path for paths in zones.values() for path in paths}:
        package = repo / folder
        (package / "src").mkdir(parents=True)
        (package / "Cargo.toml").write_text(f'[package]\nname = "{package.name}"\nversion = "0.1.0"\n')
        (package / "src" / "x.rs").write_text("pub fn x() {}\n")
    (repo / "Makefile").write_text("check:\n\t@true\n")
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "add", ".")
    git_out(repo, "commit", "-qm", "initial")
    manifest = tmp_path / "team manifest.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\norchestrator = "Orchestrator"\n'
                        f'[env]\nZONE_CHECK_CMD = {json.dumps(slot)}\n'
                        + ''.join(f'[[lanes]]\nname = {json.dumps(zone)}\npath = "."\n'
                                  f'owns = {json.dumps(paths)}\n' for zone, paths in zones.items()))
    return repo, manifest


def tool_check_base_repo(tmp_path, version, old_finding, custom_rules):
    """A request worktree with a quality rule, an old or added finding, and an isolated tm environment."""
    repo = tmp_path / "repo"
    repo.mkdir()
    tools = repo / "tools"
    tools.mkdir()
    rules = tools / "quality.toml" if custom_rules else repo / "temperare.toml"
    rules.write_text('version = 1\nowner = "test"\n[[rule]]\nid = "unused-import"\n'
                     'engine = "ruff"\ncheck = "F401"\npaths = ["**/*.py"]\nfix = "Remove import."\n')
    source = tools / "a.py"
    source.write_text("import os\n" if old_finding and version == "v54" else "VALUE = 1\n")
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "add", ".")
    git_out(repo, "commit", "-qm", "initial")
    git_out(repo, "branch", "integration")
    if old_finding and version == "v55":
        source.write_text("import os\n")
        git_out(repo, "commit", "-qam", "zone boundary")
    base = git_out(repo, "rev-parse", "HEAD")
    tree = tmp_path / "request"
    git_out(repo, "worktree", "add", "-qb", "request", str(tree), base)
    source = tree / "tools" / "a.py"
    source.write_text(source.read_text() + ("VALUE = 1\n" if old_finding else "import os\n"))
    git_out(tree, "commit", "-qam", "request change")
    team_root = tmp_path / "team"
    records = team_root / "land" / "wo"
    records.mkdir(parents=True)
    if version == "v55":
        (records / "request.json").write_text(json.dumps({"wo": "request", "tree": str(tree), "zone_boundary": base}))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(team_root))}\n'
                        f'[land]\nv55 = {str(version == "v55").lower()}\n'
                        + ('check_rules = "tools/quality.toml"\n' if custom_rules else ""))
    home = tmp_path / "home"
    home.mkdir()
    env = environment(home)
    tm = shutil.which("tm") or str(Path.home() / ".local" / "bin" / "tm")
    env["PATH"] = str(Path(tm).parent) + os.pathsep + env.get("PATH", os.defpath)
    return tree, manifest, env


def cut_request(root: Path, seeds: dict, author: tuple, manifest_tail: str, zone: str, request: str):
    """Under root: a repo of seeds (relative path: text) committed on main by author (name, email), with branch
    integration; team.toml, repo and worktree_root then manifest_tail; request cut in zone by wo-cut. Each command
    runs with env: no GIT_, JJ_, CODETEAM_ or HERDR_ names, HOME under root, no global or system git config, no git
    prompt, no ssh agent, a tmutil on PATH that does nothing. Returns SimpleNamespace(env, manifest, folder, repo):
    folder is the request folder wo-cut printed; env is a dict the test may extend."""
    repo, home, stubs = root / "repo", root / "home", root / "bin"
    for path in (repo, home, stubs):
        path.mkdir()
    (stubs / "tmutil").write_text("#!/bin/sh\nexit 0\n")
    (stubs / "tmutil").chmod(0o755)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_"))}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", LC_ALL="C", SSH_AUTH_SOCK=str(root / "unused-ssh"),
               PATH=f"{stubs}:{env.get('PATH', os.defpath)}")
    for name, text in seeds.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", author[0]), ("config", "user.email", author[1]),
                 ("config", "commit.gpgSign", "false"), ("add", "."), ("commit", "-qm", "seed"),
                 ("branch", "integration")):
        run_ok(["git", *args], repo, env)
    manifest = root / "team.toml"
    manifest.write_text(f"repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root / 'team'))}\n"
                        + manifest_tail)
    folder = Path(run_ok([LAND, manifest, "wo-cut", zone, request], repo, env))
    return SimpleNamespace(env=env, manifest=manifest, folder=folder, repo=repo)
