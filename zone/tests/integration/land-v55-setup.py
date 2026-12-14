"""The setup the land tests in this folder share: load_entry and team, bound from tests/unit/land-v55-setup.py, which
holds their one copy; environment and isolated_env, a child's environment with HOME and the build queue in a test
folder; COMMITTER, git's author and committer for a HOME with no .gitconfig; git and git_out, a git command in a
repository; land_module, bin/codeteam-land loaded for one pytest test; promote_repo, the promotion-intent repo and
team; v55_team, an isolated seeded v5.5 team; run_ok, a command that must exit 0; cut_request, a seeded repo, its
manifest and a request cut by wo-cut; waits_for and FORTY_FINDINGS, G7 steps; g7_team, a v55 team with G7 steps
stored; dependent_crates_team, a committed repo of crates base and user (user depending on base), its environment
with a fake codegraph naming base's test, and its v55 manifest; partner_repo, a real Git landing set with partner
merge shapes and their commit IDs; failing_zit_team, a v55 team whose ZIT passes until a fail-zit file exists;
and disk_free_helper, a lib/dan/buildq/capacity.py whose disk_free_gib gives one free-space value for /clone.

A test file gets it with `setup = importlib.import_module("land-v55-setup")`: this folder is first on sys.path both as
`python3 FILE` and under pytest's prepend import mode. The runners also run this file as a script, so importing it
only defines names. It holds no state, since sys.modules keeps one copy for every file of a run (test_land_guard_walls.py
loads a copy of its own by path, under another name, so tests/unit's module of this name never stands in). tests/unit's
land-v54.py, land-v55-refused-publish.py, land-v55-send-back.py and land-v55-zit-passes.py, which tests here run,
import this module under that name for load_entry. It runs past 150 lines because the G7 helpers, which only
test_land_v55_g7_run.py uses, dependent_crates_team, which only test_land_v55_g7_dependent_compile.py uses,
partner_repo and its merge-shape helpers, which only test_land_guard_walls.py uses,
failing_zit_team, which only test_land_v55_folder_join_removes.py uses, and disk_free_helper, which only
land-v55-disk-check.py uses, are kept with the folder's shared land setup rather than in files of their own.
"""
from contextlib import contextmanager
import importlib.machinery
import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock, patch

import pytest

# By path under its own name: that file is also land-v55-setup, so importing the name would return this module.
_unit_loader = importlib.machinery.SourceFileLoader(
    "land_v55_unit_setup", str(Path(__file__).resolve().parents[3] / "tests" / "unit" / "land-v55-setup.py"))
_unit = importlib.util.module_from_spec(importlib.util.spec_from_loader(_unit_loader.name, _unit_loader))
_unit_loader.exec_module(_unit)
LAND, load_entry, team, tm_folders, no_seat = _unit.LAND, _unit.load_entry, _unit.team, _unit.tm_folders, _unit.no_seat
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
    """A new bin/codeteam-land module named name for one test, through monkeypatch: GIT_, CODETEAM_ and HERDR_ names
    gone from os.environ, the ssh socket and build queue in tmp_path, no global or system git config, no git
    prompt, and the module in sys.modules until the test ends."""
    for key in list(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", "HERDR_")):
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


def disk_free_helper(root: Path, free) -> Path:
    """root/lib/dan/buildq/capacity.py, whose disk_free_gib answers free for "/clone" and None for any other path."""
    helper = root / "lib/dan/buildq/capacity.py"
    helper.parent.mkdir(parents=True, exist_ok=True)
    helper.write_text(f"def disk_free_gib(path, *, proc):\n    return {{'/clone': {free!r}}}.get(path)\n")
    return helper


def git_out(repo, *args):
    """git args in repo as author t <t@t>, raising on a failure; its output, stripped."""
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def folderless_move(tmp_path, monkeypatch):
    """A real git repository and a ccwuji process that refuses each move."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "commit", "--allow-empty", "-qm", "base")
    git_out(repo, "branch", "zone/deck")
    git_out(repo, "commit", "--allow-empty", "-qm", "advance main")
    (tmp_path / "zwt/web").mkdir(parents=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    ccwuji = tmp_path / "ccwuji"
    ccwuji.write_text('#!/bin/sh\nprintf \'%s\\n\' '
                      '\'{"ok":false,"outcome":"refused","exit":3,'
                      '"lines":["no squash-of"]}\'\nexit 3\n')
    ccwuji.chmod(0o755)
    cl = load_entry("cl_folderless_move", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", str(ccwuji))
    move = Mock(wraps=cl.codeteam_jj.move_zones)
    monkeypatch.setattr(cl.codeteam_jj, "move_zones", move)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=repo, m={}, v55=True,
                           c=lambda key, default: default, notify=Mock())
    return cl, team, move


@pytest.fixture
def moved_deck_team(tmp_path, monkeypatch):
    """A real deck worktree behind main and a ccwuji process that fast-forwards it."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git_out(repo, "init", "-q", "-b", "main")
    for zone in ("deck", "web"):
        (repo / zone).mkdir()
        (repo / zone / "file").write_text(zone + "\n")
    git_out(repo, "add", ".")
    git_out(repo, "commit", "-qm", "base")
    git_out(repo, "branch", "zone/deck")
    deck = tmp_path / "zwt/deck"
    deck.parent.mkdir()
    git_out(repo, "worktree", "add", "-q", str(deck), "zone/deck")
    git_out(repo, "commit", "--allow-empty", "-qm", "advance main")
    git_out(repo, "branch", "zone/web")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n'
                        '[[lanes]]\nname = "deck"\npath = "deck"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    ccwuji = tmp_path / "ccwuji"
    ccwuji.write_text('#!/bin/sh\nset -e\nif [ "$1" = after-publish ]; then\n'
                      f'  git -C {shlex.quote(str(deck))} merge --ff-only main >&2\n'
                      '  printf \'%s\\n\' \'{"ok":true,"moved":["web","deck"]}\'\n'
                      'else\n  printf \'%s\\n\' \'{"ok":true}\'\nfi\n')
    ccwuji.chmod(0o755)
    cl = load_entry("cl_moved_deck", run=None, env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", str(ccwuji))
    team = cl.Team(manifest)
    team.notify = Mock()
    return cl, team


def _partner_merge(root, repo, trees, shape):
    target = "B" if shape == "B" else "A"
    other = "A" if target == "B" else "B"
    git_out(trees[target], "merge", "-q", "--no-ff", "--no-edit", f"wo/{other}")


def _partner_side(root, repo, trees, shape):
    side = root / "side"
    git_out(repo, "worktree", "add", "-q", "-b", "side", str(side), "wo/A")
    (side / "B").mkdir()
    (side / "B/x.txt").write_text("A side branch edit\n")
    git_out(side, "add", "B/x.txt")
    git_out(side, "commit", "-qm", "A side branch edit")
    for zone in ("A", "B"):
        git_out(trees[zone], "merge", "-q", "--no-ff", "--no-edit", "side")


def _partner_c(root, repo, trees, shape):
    tree_c = root / "C"
    git_out(repo, "worktree", "add", "-q", "-b", "wo/C", str(tree_c), "integration")
    (tree_c / "C").mkdir()
    (tree_c / "C/c.txt").write_text("C work\n")
    git_out(tree_c, "add", "C/c.txt")
    git_out(tree_c, "commit", "-qm", "C work")
    git_out(trees["B"], "merge", "-q", "--no-ff", "--no-edit", "wo/C")
    _partner_merge(root, repo, trees, shape)


def _partner_ff(root, repo, trees, shape):
    if shape == "partner-ff":
        git_out(trees["B"], "merge", "-q", "--no-ff", "--no-edit", "wo/A")
    git_out(trees["A"], "merge", "-q", "--ff-only", "wo/B")


def _partner_edit(root, repo, trees, shape):
    git_out(trees["A"], "merge", "-q", "--no-ff", "--no-commit", "wo/B")
    path = trees["A"] / {"evil": "B/x.txt", "evil-ff": "C/x.txt", "edit": "A/merge.txt"}[shape]
    path.parent.mkdir(exist_ok=True)
    path.write_text("merge edit\n")
    git_out(trees["A"], "add", str(path.relative_to(trees["A"])))
    git_out(trees["A"], "commit", "-qm", "merge with edit")
    if shape == "evil-ff":
        git_out(trees["B"], "merge", "-q", "--ff-only", "wo/A")


def partner_repo(cl, root, merge_into, outside=False):
    """A and B work orders under root, with merge_into's history; returns team, trees and commit IDs."""
    repo = root / "repo"
    repo.mkdir()
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "commit", "-q", "--allow-empty", "-m", "base")
    git_out(repo, "branch", "integration")
    git_out(repo, "branch", "landing")
    manifest = root / "team.toml"
    manifest.write_text(
        f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
        '[[lanes]]\nname = "A"\npath = "A"\n'
        '[[lanes]]\nname = "B"\npath = "B"\n'
        '[[lanes]]\nname = "C"\npath = "C"\n'
        '[land]\ndocs_only_suffixes = [".txt"]\n'
    )
    team = cl.Team(manifest)
    trees = {zone: root / zone for zone in ("A", "B")}
    commits = {}
    for zone in ("A", "B"):
        base = "wo/A" if zone == "B" and merge_into == "ff" else "integration"
        git_out(repo, "worktree", "add", "-q", "-b", f"wo/{zone}", str(trees[zone]), base)
        path = trees[zone] / zone / f"{zone.lower()}.txt"
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"{zone} work\n")
        git_out(trees[zone], "add", ".")
        git_out(trees[zone], "commit", "-qm", f"{zone} work")
        commits[zone] = git_out(trees[zone], "rev-parse", "HEAD")
    if outside:
        path = trees["A"] / "B" / "x.txt"
        path.parent.mkdir()
        path.write_text("A outside edit\n")
        git_out(trees["A"], "add", "B/x.txt")
        git_out(trees["A"], "commit", "-qm", "A outside edit")
    shapes = {"side": _partner_side, "C": _partner_c, "ff": _partner_ff, "partner-ff": _partner_ff,
              "evil": _partner_edit, "evil-ff": _partner_edit, "edit": _partner_edit}
    shapes.get(merge_into, _partner_merge)(root, repo, trees, merge_into)
    commits["merge"] = git_out(trees["A"], "rev-parse", "HEAD")
    return team, trees, commits


@contextmanager
def v55_team(root: Path, cl, *, land_extra: str = "", lane_extra: str = ""):
    """An isolated environment and seeded v5.5 team, with optional manifest settings, for the context's lifetime."""
    home = root / "home"
    home.mkdir()
    env = isolated_env(home)
    env["XDG_CONFIG_HOME"] = str(home / "config")
    with patch.dict(os.environ, env, clear=True):
        repo = root / "repo"
        repo.mkdir()
        for args in (("init", "-q", "-b", "main"), ("config", "user.name", "Fixture"),
                     ("config", "user.email", "fixture@local"), ("config", "commit.gpgSign", "false")):
            git(repo, *args)
        (repo / "app").mkdir()
        (repo / "app" / "a.txt").write_text("seed\n")
        for args in (("add", "."), ("commit", "-qm", "seed"), ("branch", "integration"), ("branch", "landing")):
            git(repo, *args)
        manifest = root / "team.toml"
        manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root / "team"))}\n'
                            f'[land]\nv55 = true\nseed_index = false\n{land_extra}'
                            f'[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n{lane_extra}')
        yield cl.Team(manifest)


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


def cut_request(root: Path, seeds: dict, author: tuple, manifest_tail: str, zone: str, request: str):
    """Under root: a repo of seeds (relative path: text) committed on main by author (name, email), with branch
    integration; team.toml, repo and worktree_root then manifest_tail; request cut in zone by wo-cut. Each command
    runs with env: no GIT_, CODETEAM_ or HERDR_ names but CODETEAM_MANIFEST, team.toml (so share reads its
    [land] history), HOME under root holding .local/bin/ccwuji, a link to the ccwuji on PATH when there is one (share
    looks for it there), no global or system git config, no git prompt, no ssh agent, a tmutil on PATH that does
    nothing. Returns SimpleNamespace(env, manifest, folder, repo): folder is the request folder wo-cut printed; env is
    a dict the test may extend."""
    repo, home, stubs = root / "repo", root / "home", root / "bin"
    for path in (repo, home, stubs):
        path.mkdir()
    (stubs / "tmutil").write_text("#!/bin/sh\nexit 0\n")
    (stubs / "tmutil").chmod(0o755)
    if ccwuji := shutil.which("ccwuji"):
        (home / ".local/bin").mkdir(parents=True)
        (home / ".local/bin/ccwuji").symlink_to(ccwuji)
    manifest = root / "team.toml"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "CODETEAM_", "HERDR_"))}
    env.update(CODETEAM_MANIFEST=str(manifest), HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", LC_ALL="C", SSH_AUTH_SOCK=str(root / "unused-ssh"),
               PATH=f"{stubs}:{env.get('PATH', os.defpath)}")
    for name, text in seeds.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", author[0]), ("config", "user.email", author[1]),
                 ("config", "commit.gpgSign", "false"), ("add", "."), ("commit", "-qm", "seed"),
                 ("branch", "integration")):
        run_ok(["git", *args], repo, env)
    manifest.write_text(f"repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root / 'team'))}\n"
                        + manifest_tail)
    folder = Path(run_ok([LAND, manifest, "wo-cut", zone, request, "--goal", "goal", "--done", "done"], repo, env))
    return SimpleNamespace(env=env, manifest=manifest, folder=folder, repo=repo)


def waits_for(name, other):
    """A step that makes its file, then passes only once the other step's file exists: both pass only side by side."""
    return {"step": name, "command": (f': > {name}; i=0; while [ ! -f {other} ] && [ "$i" -lt 200 ]; '
                                      f'do sleep 0.1; i=$((i + 1)); done; [ -f {other} ]')}


# A failing step that prints 40 findings: line 1 sits outside step_results' last-30-line tail.
FORTY_FINDINGS = 'i=1; while [ $i -le 40 ]; do echo "src/a.py:$i finding"; i=$((i+1)); done; exit 1'


@pytest.fixture
def fake_ccjin(tmp_path):
    def make(initial, fresh, receipt=None, flaky_ok=False):
        ccjin = tmp_path / "ccjin"
        ccjin.write_text(f'''#!{sys.executable}
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with open("calls.jsonl", "a") as log:
    log.write(json.dumps([os.getcwd(), args]) + "\\n")
state = Path("verdict")
if {receipt!r} is not None and not state.exists():
    state.write_text({receipt!r})
if args[0] == "run" and ("--fresh" in args or not state.exists()):
    state.write_text({fresh!r} if "--fresh" in args else {initial!r})
verdict = state.read_text() if state.exists() else "unproven"
failures = [{{"name": "test_bad", "place": "app/a.py:1", "message": "bad"}}] if verdict == "failed" else []
print(json.dumps({{"checks": [{{"id": "X", "verdict": verdict, "covers": ["app"],
                               "failures": failures, "flaky": []}}]}}))
sys.exit({{"proven": 0, "failed": 1, "broken": 5, "flaky": 0 if {flaky_ok!r} else 7, "unproven": 6}}[verdict])
''')
        ccjin.chmod(0o755)
        return ccjin
    return make


@pytest.fixture
def cover_ccjin(tmp_path, monkeypatch):
    """ccjin selecting X for b/, but not a/, with a proven base receipt."""
    ccjin = tmp_path / "ccjin"
    ccjin.write_text(f'''#!{sys.executable}
import json, sys
args = sys.argv[1:]
checks = [] if args[0] == "status" and any(arg.startswith("a/") for arg in args) else [
    {{"id": "X", "verdict": "proven", "covers": ["b"], "failures": [], "flaky": []}}]
print(json.dumps({{"checks": checks}}))
''')
    ccjin.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ.get('PATH', os.defpath)}")
    return ccjin


@pytest.fixture
def cover_landing(ccwuji_sandbox, tmp_path, monkeypatch):
    """Land real squashes in an isolated ccwuji team, leaving G7 waiting."""
    _, command, ccwuji, make_repo = ccwuji_sandbox

    def make(zones, change=None):
        path = os.environ.get("PATH", os.defpath)
        cl = load_entry("cl_cover_landing", run=None, register=True)
        monkeypatch.setenv("PATH", path)
        repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), remote="remote.git")
        command(repo, "git", "config", "user.name", "Test")
        command(repo, "git", "config", "user.email", "test@example.invalid")
        manifest = tmp_path / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                            '[[lanes]]\nname = "a"\npath = "a"\nowns = ["a"]\ntest = "true"\n'
                            '[[lanes]]\nname = "b"\npath = "b"\nowns = ["b"]\ntest = "true"\n'
                            '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\n')
        monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
        team = cl.Team(manifest, create=True)
        team.notify = Mock()
        cl.ensure_ccwuji_repo(team)
        base = command(repo, "git", "rev-parse", "main")
        squashes = {}
        for zone in zones:
            request = tmp_path / f"request-{zone}"
            paths = ["a", "b"] if change == "rename" else [zone]
            ccwuji(repo, "folder", "request", zone, f"r-{zone}", str(request), "--paths", *paths, "--actor", "test")
            if change == "rename":
                command(request, "git", "mv", "b/file", "a/moved")
            elif change == "also":
                (request / zone / "also").write_text("also input\n")
            else:
                (request / zone / "file").write_text(f"{zone} work\n")
            ccwuji(request, "save", f"{zone} work")
            ccwuji(request, "join")
            squash = ccwuji(repo, "squash", zone, f"--message=change {zone}", "--actor", "test")
            squashes[zone] = squash
            cl.cmd_approve(team, SimpleNamespace(change=squash["change_id"], commit=squash["commit"], with_fix=None))
        cl.record_positions(team, {"refs/heads/main": base, "refs/heads/integration": base}, "test")
        monkeypatch.delenv("CODETEAM_SESSION", raising=False)
        cl.cmd_land_change(team, SimpleNamespace(change=None, all=True))
        rec = json.loads((team.dir / cl.LANDING_FILE).read_text())
        team.notify.reset_mock()
        team.cfg["root_files"] = ["jin.toml"]
        return cl, team, team.root / cl.INTEGRATION_FOLDER, rec, squashes
    return make


def g7_team(monkeypatch, tmp_path, steps):
    """A v55 cl.Team under tmp_path with its integration folder made and steps stored as the landing's g7: (cl, team,
    folder)."""
    cl = load_entry("cl_g7_run", run=None, env=isolated_env(tmp_path / "home"), clear=True, register=True)
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "build-queue"))
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\nv55 = true\n')
    team = cl.Team(manifest, create=True)
    folder = team.root / cl.INTEGRATION_FOLDER
    folder.mkdir(parents=True)
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"g7": steps}))
    return cl, team, folder


def dependent_crates_team(tmp_path):
    """Under tmp_path: repo, crates base and user (user depending on base by path), base's lib.rs, NOTES.md and
    test, and owners.json, committed; env, isolated_env with a fake codegraph naming base's test as affected; and
    manifest, a v55 team with test_owners, ZONE_CHECK_CMD and lanes base and user. Returns (repo, env, manifest)."""
    repo = tmp_path / "repo"
    for crate in ("base", "user"):
        folder = repo / "crates" / crate
        folder.mkdir(parents=True)
        dependencies = '\n[dependencies]\nbase = { path = "../base" }\n' if crate == "user" else ""
        (folder / "Cargo.toml").write_text(f'[package]\nname = "{crate}"\nversion = "0.1.0"\n{dependencies}')
    changed = repo / "crates/base/src/lib.rs"
    changed.parent.mkdir(parents=True)
    changed.write_text("pub fn base() {}\n")
    (repo / "crates/base/NOTES.md").write_text("Notes\n")
    affected = repo / "crates/base/tests/test_base.rs"
    affected.parent.mkdir(parents=True)
    affected.write_text("#[test]\nfn test_base() {}\n")
    (repo / "owners.json").write_text(json.dumps({"lanes": {"base": ["test_base"], "user": ["test_user"]}}))
    home = tmp_path / "home"
    home.mkdir()
    env = isolated_env(home)
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.invalid", "-c", "user.name=Test",
                    "commit", "-qm", "initial"], check=True, env=env)
    (repo / ".codegraph").mkdir()
    (repo / ".codegraph" / "codegraph.db").touch()
    codegraph = tmp_path / "codegraph"
    codegraph.write_text('#!/bin/sh\nprintf \'%s\\n\' \'{"affectedTests": ["crates/base/tests/test_base.rs"]}\'\n')
    codegraph.chmod(0o755)
    env["CODETEAM_CODEGRAPH"] = str(codegraph)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'''repo = "{repo}"
worktree_root = "{tmp_path / 'team'}"
[land]
enabled = true
v55 = true
test_owners = "owners.json"
[env]
ZONE_CHECK_CMD = "make check"
[[lanes]]
name = "base"
path = "."
owns = ["crates/base"]
[[lanes]]
name = "user"
path = "."
owns = ["crates/user"]
''')
    return repo, env, manifest


def skip_zone_fixture(cl):
    @pytest.fixture
    def skip_zone(tmp_path, request, monkeypatch):
        folder, command = request.param
        repo = tmp_path / "repo"
        (repo / "app").mkdir(parents=True)
        if folder:
            for name in ("test_z.py", "test_a.py"):
                path = repo / "app" / folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("def test_probe(): pass\n")
        subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@invalid",
                        "commit", "-qm", "seed", "--allow-empty"], check=True)
        manifest = tmp_path / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                            f'[land]\nhistory = "ccwuji"\ntest = {json.dumps(command)}\ncheck = ""\ngates = ""\n'
                            f'[env]\nTMPDIR = "{tmp_path}"\n'
                            '[[lanes]]\nname = "app"\npath = "app"\n')
        # share reads its [land] history from CODETEAM_MANIFEST on every call.
        monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
        return cl.Team(manifest), repo
    return skip_zone


# The folder-join tests' team: its ZIT command fails once the test writes root/"fail-zit".
@contextmanager
def failing_zit_team(root: Path, cl):
    """v55_team under root whose app lane's ZIT passes until root/"fail-zit" exists, for the context's lifetime."""
    command = shlex.join(["test", "!", "-e", str(root / "fail-zit")])
    with v55_team(root, cl, lane_extra=f'test = {json.dumps(command)}\n') as team:
        yield team
