"""Puts the repo's share/ on sys.path once, so the pytest files here import share modules by name, and gives the
shared lane's tests eleven fixtures: `ccwuji_seeds`, the session's builder of seed git repositories; `ccwuji_sandbox`, an
isolated team under history "ccwuji" with a builder for its git repository; `ccwuji_module_sandbox`, the same team held for a
whole module; `seam_repo`, a two-zone ccwuji repo in `ccwuji_sandbox`'s team with `ccwuji init` run; `jj_sandbox`, an empty repo folder for real jj with an
isolated jj and git configuration; `seen_changes_workspace`, a sparse colocated jj workspace in a cleared environment
with a fresh `jj_seen_changes`; `commit_of_case`, a builder for one `commit_of` case's folder, config and fake
process runner; `jj_real_seed`, the session's git seed (folder, commit) that test_codeteam_jj_real.py's `sandbox`
and the module templates built by test_codeteam_jj_real_template.py's `_template` copy
from; `scene_seed`, the session's git seed folder, which no test in zone/tests uses now; `real_jj_sandbox`, test_codeteam_jj_real.py's real jj/Git sandbox under the team root; and `real_jj_tools`,
that module's copy of codeteam_jj and its `_record` helper.

No fixture here is autouse and there are no hooks; the one setting that reaches other lanes' tests in this folder is
`collect_ignore`, which names two helper files only. The hyphenated scripts here run as `python3 FILE` and set up
their own imports; those that call pytest.main, and those jin.toml runs through pytest (they define test_ functions
and have no `__main__` or top-level exit), load this file too.

Longer than 150 lines because it is this folder's one setup file (small-files rule 4): every fixture the folder's
pytest files share lives here, and so do their helpers `ccwuji_team`, used by `ccwuji_sandbox` and
`ccwuji_module_sandbox`, and the seed builders `_build_seed` and `_build_jj_real_seed`, each used by one fixture here. This lane's files here are conftest.py and
test_codeteam_*.py, so its helpers (test_codeteam_jj_real_sandbox.py, test_codeteam_ccwuji_landing_wuji.py) carry
test_ names pytest would collect as test files: collect_ignore keeps a folder run off them, and a run that names one
explicitly collects zero tests from it.
"""
import functools
import importlib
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

collect_ignore = ["test_codeteam_jj_real_sandbox.py", "test_codeteam_ccwuji_landing_wuji.py"]

# The installed ccwuji release, found on PATH; every ccwuji fixture skips when it is None (not installed), below
# codeteam_jj.CCWUJI_MIN_VERSION, or its version cannot be read.
CCWUJI = shutil.which("ccwuji")

# CCWUJI's version tuple, or a string saying what was read instead, once _ccwuji_version has run.
_CCWUJI_VERSION = []

SHARE = str(Path(__file__).resolve().parents[3] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)

_SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_open_folders_sandbox",
    Path(__file__).resolve().parents[1] / "integration" / "test_codeteam_jj_real.py",
)
_REAL = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_REAL)
real_jj_sandbox = _REAL.sandbox


@pytest.fixture
def real_jj_tools():
    """Return (jj_folders, _record) from test_codeteam_jj_real.py, the module real_jj_sandbox comes from."""
    return _REAL.jj_folders, _REAL._record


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
    """Load tests/integration/quiet_seed.py on first use, so only the seed builders' users (ccwuji_seeds, jj_real_seed and
    scene_seed) need it, and return its quiet_seed."""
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


def _build_jj_real_seed(folder):
    """Build test_codeteam_jj_real.py's sandbox seed in folder with git only, under the sandbox env (_isolate) set for
    the build, and return (folder, the seed commit): jj.toml, an empty git-global, a bare remote.git and repo holding
    five files in one commit pushed -u to it. Both repos have background maintenance off before their first commit or
    push, so a copy does not race git's maintenance.lock."""
    box = _REAL.Sandbox(folder)
    quiet_seed = _quiet_seed()
    with pytest.MonkeyPatch.context() as patch:
        _REAL._isolate(patch, box)
        (folder / "git-global").write_text("")
        assert _REAL.jj_folders.write_config(
            box.config, user_name='Integration "JJ" Tester',
            user_email="jj-integration@example.invalid", base_bookmark="main",
        ) is True
        box.git("init", "--bare", "-b", "main", str(box.remote), cwd=folder)
        quiet_seed(box.remote, bare=True)
        box.git("init", "-b", "main", str(box.repo), cwd=folder)
        quiet_seed(box.repo)
        files = {
            "zone/src/widget.py": "VALUE = 'seed'\n",
            "zone/deps/helper.py": "HELPER = 'dependency'\n",
            "other/hidden.txt": "other zone\n",
            "docs/design.md": "unrelated design\n",
            "Makefile": "all:\n\t@true\n",
        }
        for name, text in files.items():
            path = box.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        box.git("add", ".")
        box.git("commit", "-m", "seed sparse workspace fixtures")
        box.git("remote", "add", "origin", str(box.remote))
        box.git("push", "-u", "origin", "main")
        return folder, box.git("rev-parse", "HEAD")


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


@pytest.fixture(scope="session")
def jj_real_seed(tmp_path_factory):
    """Return (folder, commit): the seed test_codeteam_jj_real.py's `sandbox` and the module templates (`_template` in
    test_codeteam_jj_real_template.py) copy from, built once per session by _build_jj_real_seed in a fresh folder; only
    git runs there, so it need not sit under the team root."""
    return _build_jj_real_seed(tmp_path_factory.mktemp("jj-real-seed"))


# Identity and signing for scene_seed's commit (scene_seed has no user in zone/tests now), given on the command line because git's config files are off while
# the seed is built.
SCENE_GIT = ("git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false")


@pytest.fixture(scope="session")
def scene_seed(tmp_path_factory):
    """Return the folder holding a git seed for a move-zones scene (no test in zone/tests uses it now), built once per session with no GIT_* or JJ_* variable from the
    caller, no git system file and git's global file os.devnull: a bare origin.git, and repo on main with zone/widget.py
    and base.txt in one commit "seed", origin added and main pushed to it. Both have background maintenance off before
    the first commit or push, so a copy does not race git's maintenance.lock."""
    seed = tmp_path_factory.mktemp("move-zones-seed")
    repo = seed / "repo"
    quiet_seed = _quiet_seed()
    with pytest.MonkeyPatch.context() as patch:
        for key in list(os.environ):
            if key.startswith(("GIT_", "JJ_")):
                patch.delenv(key)
        patch.setenv("GIT_CONFIG_NOSYSTEM", "1")
        patch.setenv("GIT_CONFIG_GLOBAL", os.devnull)

        def git(*args, cwd=repo):
            subprocess.run([*SCENE_GIT, *args], cwd=cwd, check=True, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL)

        git("init", "--bare", "-b", "main", str(seed / "origin.git"), cwd=seed)
        quiet_seed(seed / "origin.git", bare=True)
        git("init", "-b", "main", str(repo), cwd=seed)
        quiet_seed(repo)
        (repo / "zone").mkdir()
        (repo / "zone" / "widget.py").write_text("seed\n")
        (repo / "base.txt").write_text("base\n")
        git("add", ".")
        git("commit", "-m", "seed")
        git("remote", "add", "origin", str(seed / "origin.git"))
        git("push", "-u", "origin", "main")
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
def jj_sandbox(tmp_path, monkeypatch):
    """Return the empty folder tmp_path/repo for real jj, with no GIT_* or JJ_* variable from the caller, jj's user
    config in tmp_path/jj.toml, XDG config and git's global file under tmp_path, no git system file, and
    /opt/homebrew/bin first on PATH."""
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_")):
            monkeypatch.delenv(key)
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "Test User"\nemail = "test@example.invalid"\n')
    monkeypatch.setenv("JJ_CONFIG", str(config))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PATH", "/opt/homebrew/bin:" + os.environ.get("PATH", ""))
    tree = tmp_path / "repo"
    tree.mkdir()
    return tree


# Dropped from sys.modules around each seen_changes_workspace test so each case imports them fresh.
MODULES = ("codeteam_jj_seen_changes", "codeteam_jj_git_noise", "codeteam_jj_at_parents", "codeteam_jj_at_commit",
           "codeteam_partner_delta", "codeteam_set_member", "codeteam_jj_folder_sparse", "codeteam_jj", "team_jj_config")


@pytest.fixture
def seen_changes_workspace(tmp_path, monkeypatch):
    """Yield (ws, git, jj, seen_changes, mark_member) for a colocated jj repo at tmp_path/repo (src/a.txt and
    docs/b.txt committed on main) and its workspace tmp_path/ws on main with only src in its sparse patterns. The
    whole environment is cleared, then PATH, HOME, XDG_CONFIG_HOME, git's config files and author/committer and
    JJ_CONFIG are set; skips when /opt/homebrew/bin/jj is not executable. git(*args, cwd) returns stdout; jj(*args,
    cwd) returns stripped stdout; seen_changes is a freshly imported jj_seen_changes; mark_member() writes the request
    record tmp_path/wo/ws.json naming ws as a member of set "S"."""
    jj_bin = "/opt/homebrew/bin/jj"
    if not os.access(jj_bin, os.X_OK):
        pytest.skip("jj is not executable")
    for key in list(os.environ):
        monkeypatch.delenv(key)
    for key, value in {
        "PATH": "/opt/homebrew/bin:/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }.items():
        monkeypatch.setenv(key, value)
    config = tmp_path / "jj-config.toml"
    config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n[ui]\neditor = "false"\n')
    monkeypatch.setenv("JJ_CONFIG", str(config))
    repo, ws = tmp_path / "repo", tmp_path / "ws"
    (repo / "src").mkdir(parents=True)
    (repo / "src/a.txt").write_text("source\n")
    (repo / "docs").mkdir()
    (repo / "docs/b.txt").write_text("docs\n")

    def git(*args, cwd):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout

    def jj(*args, cwd):
        return subprocess.run([jj_bin, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    def mark_member():
        record = ws.parent / "wo" / "ws.json"
        record.parent.mkdir()
        record.write_text(json.dumps({"tree": str(ws), "v55_set": "S"}))

    git("init", "-q", "-b", "main", cwd=repo)
    git("add", ".", cwd=repo)
    git("commit", "-qm", "initial", cwd=repo)
    jj("git", "init", "--colocate", cwd=repo)
    jj("workspace", "add", str(ws), "--name", "ws", "-r", "main", "--sparse-patterns", "empty", cwd=repo)
    jj("sparse", "set", "--add", "src", cwd=ws)
    for name in MODULES:
        sys.modules.pop(name, None)
    try:
        yield ws, git, jj, importlib.import_module("codeteam_jj_seen_changes").jj_seen_changes, mark_member
    finally:
        for name in MODULES:
            sys.modules.pop(name, None)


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
