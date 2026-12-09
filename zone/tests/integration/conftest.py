"""Puts the repo's share/ on sys.path once, so the pytest files here import share modules by name, and gives the
shared lane's tests five fixtures: `ccwuji_seeds`, the session's builder of seed git repositories; `ccwuji_sandbox`, an
isolated team under history "ccwuji" with a builder for its git repository; `ccwuji_module_sandbox`, the same team held for a
whole module; `seam_repo`, a two-zone ccwuji repo in `ccwuji_sandbox`'s team with `ccwuji init` run; and
`commit_of_case`, a builder for one `commit_of` case's folder, config and fake process runner.

No fixture here is autouse and there are no hooks; the one setting that reaches other lanes' tests in this folder is
`collect_ignore`, which names one helper file only. The hyphenated scripts here run as `python3 FILE` and set up
their own imports; those that call pytest.main, and those jin.toml runs through pytest (they define test_ functions
and have no `__main__` or top-level exit), load this file too.

Longer than 150 lines because it is this folder's one setup file (small-files rule 4): every fixture the folder's
pytest files share lives here, and so do their helpers `ccwuji_team`, used by `ccwuji_sandbox` and
`ccwuji_module_sandbox`, and the seed builder `_build_seed`, used by `ccwuji_seeds`. This lane's files here are
conftest.py and test_codeteam_*.py, so its helper test_codeteam_ccwuji_landing_wuji.py carries a test_ name pytest
would collect as a test file: collect_ignore keeps a folder run off it, and a run that names it explicitly collects
zero tests from it.
"""
import functools
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

collect_ignore = ["test_codeteam_ccwuji_landing_wuji.py"]

# The installed ccwuji release, found on PATH; every ccwuji fixture skips when it is None (not installed), below
# codeteam_jj.CCWUJI_MIN_VERSION, or its version cannot be read.
CCWUJI = shutil.which("ccwuji")

# CCWUJI's version tuple, or a string saying what was read instead, once _ccwuji_version has run.
_CCWUJI_VERSION = []

SHARE = str(Path(__file__).resolve().parents[3] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)


class _Failed(subprocess.CalledProcessError):
    """A CalledProcessError whose message also carries the program's stdout and stderr."""

    def __str__(self):
        return f"{super().__str__()}\nstdout: {self.stdout}\nstderr: {self.stderr}"


def _command(cwd, *args):
    done = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    if done.returncode:
        raise _Failed(done.returncode, args, done.stdout, done.stderr)
    return done.stdout.strip()


@functools.lru_cache(maxsize=None)
def _quiet_seed():
    """Load tests/integration/quiet_seed.py on first use, so only the seed builder's user (ccwuji_seeds) needs it, and
    return its quiet_seed."""
    spec = importlib.util.spec_from_file_location(
        "shared_ccwuji_quiet_seed", Path(__file__).resolve().parents[3] / "tests" / "integration" / "quiet_seed.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.quiet_seed


def _build_seed(seed, user, zones, branches, content, remote):
    """Build seed/repo on main with one commit "base" holding <zone>/file for each zone, pushed to a bare seed/<remote>
    named origin when remote is given, and the branches cut from it. Each repo it creates (seed/repo, and the
    bare remote when given) has background maintenance off (maintenance.auto false, gc.auto 0) in its own config before
    its first commit or push, so a copy of it does not race git's maintenance.lock."""
    repo = seed / "repo"
    quiet_seed = _quiet_seed()
    if remote:
        _command(seed, "git", "init", "--bare", str(seed / remote))
        quiet_seed(seed / remote, bare=True)
    _command(seed, "git", "init", "-b", "main", str(repo))
    quiet_seed(repo)
    _command(repo, "git", "config", "user.name", user)
    _command(repo, "git", "config", "user.email", "test@example.invalid")
    for zone in zones:
        (repo / zone).mkdir()
        (repo / zone / "file").write_text(zone if content is None else content)
    _command(repo, "git", "add", ".")
    _command(repo, "git", "commit", "-m", "base")
    if remote:
        _command(repo, "git", "remote", "add", "origin", str(seed / remote))
        _command(repo, "git", "push", "origin", "main")
    for branch in branches:
        _command(repo, "git", "branch", branch)


@pytest.fixture(scope="session")
def ccwuji_seeds(tmp_path_factory):
    """Return seed(user, zones, branches, content, remote) -> the folder holding repo (and the bare <remote> when
    remote is given) as make_repo describes them, built once per session for each distinct set of arguments under git
    config that is off (no system file, global file os.devnull), as it is in a row."""
    built = {}

    def seed(user, zones, branches, content, remote):
        key = (user, tuple(zones), tuple(branches), content, remote)
        if key not in built:
            folder = tmp_path_factory.mktemp("ccwuji-seed")
            with pytest.MonkeyPatch.context() as patch:
                patch.setenv("GIT_CONFIG_NOSYSTEM", "1")
                patch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
                _build_seed(folder, user, zones, branches, content, remote)
            built[key] = folder
        return built[key]

    return seed


def _ccwuji_version(root):
    """Return CCWUJI's version as (major, minor, patch) from `--version --json`, run with cwd root the first time only
    in a session, or a string naming what the run gave when it failed or its version cannot be read."""
    if not _CCWUJI_VERSION:
        try:
            done = subprocess.run([CCWUJI, "--version", "--json"], cwd=root, text=True, capture_output=True)
        except OSError as error:
            _CCWUJI_VERSION.append(f"{CCWUJI} --version --json did not run: {error}")
            return _CCWUJI_VERSION[0]
        try:
            match = re.match(r"(\d+)\.(\d+)\.(\d+)", str(json.loads(done.stdout).get("version", "")))
        except (json.JSONDecodeError, AttributeError):
            match = None
        _CCWUJI_VERSION.append(
            tuple(int(part) for part in match.groups()) if done.returncode == 0 and match
            else f"exit {done.returncode}, stdout {done.stdout.strip()!r}, stderr {done.stderr.strip()!r}"
        )
    return _CCWUJI_VERSION[0]


def ccwuji_team(root, patch, seeds):
    """Set up the team that ccwuji_sandbox describes under root, its env set on patch, and return (config, command, ccwuji,
    make_repo). Skips the test when no ccwuji is on PATH, when its version (read once per session, cwd root) is below
    codeteam_jj.CCWUJI_MIN_VERSION, or when that version cannot be read; it never fails on the version."""
    import codeteam_jj

    if CCWUJI is None:
        pytest.skip("ccwuji is not on PATH")
    found = _ccwuji_version(root)
    floor = ".".join(map(str, codeteam_jj.CCWUJI_MIN_VERSION))
    if isinstance(found, str):
        pytest.skip(f"cannot read the version of ccwuji on PATH ({found}); the floor is {floor} (CCWUJI_MIN_VERSION)")
    if found < codeteam_jj.CCWUJI_MIN_VERSION:
        pytest.skip(f"ccwuji {'.'.join(map(str, found))} on PATH is below the floor {floor} (CCWUJI_MIN_VERSION)")
    patch.setattr(codeteam_jj, "CCWUJI", CCWUJI, raising=False)
    for name in ("CONFIG", "STATE", "CACHE"):
        patch.setenv(f"XDG_{name}_HOME", str(root / name.lower()))
    patch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    patch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    manifest = root / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    patch.setenv("CODETEAM_MANIFEST", str(manifest))
    config = root / "jj.toml"
    config.write_text('[user]\nname = "test"\n')

    def ccwuji(cwd, *args):
        return json.loads(_command(cwd, CCWUJI, *args, "--json"))

    def make_repo(user, zones, branches, content=None, remote=None):
        seed = seeds(user, zones, branches, content, remote)
        repo = root / "repo"
        shutil.copytree(seed / "repo", repo, symlinks=True)
        if remote:
            shutil.copytree(seed / remote, root / remote, symlinks=True)
            # The remote url is the one absolute path a seed holds.
            _command(repo, "git", "remote", "set-url", "origin", str(root / remote))
        return repo

    return config, _command, ccwuji, make_repo


@pytest.fixture
def ccwuji_sandbox(tmp_path, monkeypatch, ccwuji_seeds):
    """Return (config, command, ccwuji, make_repo) for a team under history "ccwuji" whose XDG homes stay under tmp_path and
    whose git config is off (no system file, global file os.devnull). command(cwd, *args) runs a program and returns
    its stripped stdout; ccwuji(cwd, *args) runs `ccwuji ... --json` (the one on PATH) and returns its parsed answer. On a non-zero
    exit both raise subprocess.CalledProcessError, whose message carries the program's stdout and stderr.
    make_repo(user, zones, branches, content=None, remote=None) copies the session's seed for those arguments to
    tmp_path/repo: main with one commit holding <zone>/file for each zone (its text `content`, or the zone's name when
    None), pushed to a bare tmp_path/<remote> that origin's url names when remote is given, and the branches cut from
    it; it returns the repo's path."""
    return ccwuji_team(tmp_path, monkeypatch, ccwuji_seeds)


@pytest.fixture(scope="module")
def ccwuji_module_sandbox(tmp_path_factory, ccwuji_seeds):
    """Yield (root, patch, (config, command, ccwuji, make_repo)): ccwuji_sandbox's team under one fresh root for the whole
    module, its env held set by patch until the module's last row ends, since codeteam_jj reads it while the rows run."""
    with pytest.MonkeyPatch.context() as patch:
        root = tmp_path_factory.mktemp("ccwuji-module")
        yield root, patch, ccwuji_team(root, patch, ccwuji_seeds)


@pytest.fixture
def seam_repo(ccwuji_sandbox):
    """A two-zone ccwuji repo, isolated under this test's temporary directory."""
    config, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b", "validation"), ("integration", "zone/a", "zone/b"))
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    return repo, config, command, ccwuji


@pytest.fixture
def commit_of_case(tmp_path, monkeypatch):
    """Return build(revision, history, code, output, stderr) -> (root, calls, run, selected_config, log, refs,
    verify) for one commit_of case in root = tmp_path. History "ccwuji*" or "bad-history" sets CODETEAM_MANIFEST to a
    team.toml naming history "ccwuji" ("svn" for bad-history); root gets .git, and .jj unless history is "no-jj-dir" or
    "ccwuji-no-jj"; root/jj.toml is written unless history is "ccwuji-no-config"; selected_config is None for histories "git"
    and "no-config-at", else that jj.toml. run(argv, **kwargs) records argv in calls and answers jj --version (0.40.0
    for "old-jj", else 0.47.1), the jj log argv `log`, and git's `refs` and `verify` argvs (verify exits 1 for
    "ccwuji-no-squash") with (code, output, stderr); any other process fails the test."""
    import codeteam_jj

    def build(revision, history, code, output, stderr):
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
        if history.startswith("ccwuji") or history == "bad-history":
            manifest = tmp_path / "team.toml"
            manifest.write_text('[land]\nhistory = "svn"\n' if history == "bad-history" else '[land]\nhistory = "ccwuji"\n')
            monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
        if history not in ("no-jj-dir", "ccwuji-no-jj"):
            (tmp_path / ".jj").mkdir()
        (tmp_path / ".git").mkdir()
        config = tmp_path / "jj.toml"
        if history != "ccwuji-no-config":
            config.write_text('[user]\nname = "test"\n')
        calls = []
        log = ["log", "--no-graph", "-r", revision, "-T", 'change_id ++ " " ++ commit_id ++ "\\n"']
        refs = ["for-each-ref",
                "--format=%(refname:lstrip=3) %(objectname) %(trailers:key=Wuji-Change-Id,valueonly,separator=)",
                "refs/wuji/squash/"]
        verify = ["rev-parse", "--verify", "-q", f"{revision}^{{commit}}"]

        def run(argv, **kwargs):
            calls.append(list(argv))
            if argv == [codeteam_jj.JJ, "--config", 'ui.editor="false"', "--version"]:
                return SimpleNamespace(returncode=0, stdout="jj 0.40.0\n" if history == "old-jj" else "jj 0.47.1\n",
                                       stderr="")
            if argv == [codeteam_jj.JJ, "--config", 'ui.editor="false"', *log]:
                return SimpleNamespace(returncode=code, stdout=output, stderr=stderr)
            if Path(argv[0]).name == "git" and argv[1:] in (refs, verify):
                if history == "ccwuji-no-squash" and argv[1:] == verify:
                    return SimpleNamespace(returncode=1, stdout="", stderr="")
                return SimpleNamespace(returncode=code, stdout=output, stderr=stderr)
            pytest.fail(f"unexpected process: {argv}")

        selected_config = None if history in ("git", "no-config-at") else config
        return tmp_path, calls, run, selected_config, log, refs, verify

    return build
