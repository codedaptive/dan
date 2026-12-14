"""The CODETEAM_RIT_SELECTOR hook, shared runtime module loaders, the selector run fixtures, the v5.5 sweep
test's git team fixture, the branch audit's team helper and git fixture, the request-branch sweep's
`request_sweep`, the plan-check sandbox, the manifest-history
checker run, the v5.5 zone-folder lane's real team (`v55_zone_team`), process-identity children, tokens, private or absent tmux servers and typed-line wait,
the v5.5 session-env tests' team, set_manifest, calls and launch, the no-home cwd local-bin fixture, the zone guard's `guard` team with `shell_expansion`, the `pinned_git`
runner, the preflight CLI's `fake_codegraph` and `preflight_cli_tree`, the role render's `role_team`, the real ccjin
role render's `jin_team`, and watch-agent's session-ended `session_team`."""
# Over 150 lines: this is the folder's one setup file (small-files rules 3 and 4).
import ast
from contextlib import redirect_stdout
from functools import partial
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import pwd
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from types import SimpleNamespace
from unittest.mock import Mock, patch, sentinel

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from picks import picks  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    selector = os.environ.get("CODETEAM_RIT_SELECTOR", "")
    if not selector:
        return
    # pytest needs the test_ prefix, so without dropping it the selector could never start a word in a function name.
    keep = [picks(selector, item.nodeid) or picks(selector, item.name.removeprefix("test_")) for item in items]
    dropped = [item for item, kept in zip(items, keep) if not kept]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = [item for item, kept in zip(items, keep) if kept]
    config.get_terminal_writer().line(
        f"CODETEAM_RIT_SELECTOR={selector}: {len(items)} selected, {len(dropped)} deselected")


@pytest.fixture(scope="module")
def runtime_codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


def branch_team(manifest, repo):
    return SimpleNamespace(
        m=manifest, repo=repo, base="main", lab=False, exchange="exchange",
        integration="integration", prefix="lane/", product="codeteam",
        backup=False, target="exchange",
    )


@pytest.fixture
def branch_git(runtime_codeteam, monkeypatch):
    def install(local, heads, backup="", worktrees="", merge_base=None):
        calls = []
        responses = {
            ("worktree", "list", "--porcelain"): worktrees,
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"): local,
            ("ls-remote", "--heads", "origin"): heads,
            ("ls-remote", "origin", "refs/backup/*"): backup,
        }

        responses.update(merge_base or {})

        def run(argv, **kwargs):
            calls.append(argv)
            args = tuple(argv[3:])
            if args not in responses:
                pytest.fail(f"unexpected git call: {argv}")
            return SimpleNamespace(returncode=0, stdout=responses[args])

        monkeypatch.setattr(runtime_codeteam, "subprocess", SimpleNamespace(run=run))
        return calls

    return install


@pytest.fixture
def request_sweep(runtime_codeteam, tmp_path, monkeypatch):
    t = branch_team({"land": {"enabled": True, "v55": True}}, tmp_path / "repo")
    t.root = tmp_path
    t.backup = True
    t.repo_name = "repo"
    t.lane_dir = lambda name: tmp_path / "workcrews" / name
    path = tmp_path / "wo" / "z" / "item"
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        args = argv[3:]
        stdout = ""
        rc = 0
        if args == ["ls-remote", "origin", "refs/backup/*"]:
            stdout = "abc\trefs/backup/req/z/rwt-item\n"
        elif args == ["log", "--format=%H", "--grep=^Request: item$", "-1"]:
            stdout = "abc\n"
        elif args and args[0] == "rev-parse":
            rc = 1
        elif args[:2] == ["worktree", "remove"] and path.exists():
            path.rmdir()
        return SimpleNamespace(returncode=rc, stdout=stdout, stderr="")

    monkeypatch.setattr(runtime_codeteam, "subprocess", SimpleNamespace(run=run))
    return t, path, calls


@pytest.fixture
def load_session_module(monkeypatch):
    def load(name, host):
        monkeypatch.setattr(sys, "dont_write_bytecode", True)
        spec = importlib.util.spec_from_file_location(name, ROOT / "bin" / "land_v55" / "session" / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        module.host = host
        spec.loader.exec_module(module)
        return module
    return load


@pytest.fixture
def no_home_cwd_local_bin(tmp_path, monkeypatch):
    path_dir = tmp_path / "path"
    path_dir.mkdir()
    monkeypatch.setenv("PATH", str(path_dir))
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("HOME", raising=False)
    monkeypatch.setattr(pwd, "getpwuid", Mock(side_effect=KeyError))
    tool = tmp_path / "~" / ".local" / "bin" / "faketool"
    tool.parent.mkdir(parents=True)
    tool.write_text("#!/bin/sh\nprintf ran > marker\nprintf 'faketool 1.2.3\\n'\n")
    tool.chmod(0o755)


@pytest.fixture
def preflight_lookup_cli_module(load_session_module, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    return load_session_module("preflight_lookup_cli", SimpleNamespace(
        Path=Path, preflight_lookup=Mock(return_value=(0, "")), record_plan=Mock(),
        codegraph_run=sentinel.codegraph_run,
    ))


@pytest.fixture(scope="session")
def selector_env():
    """Build the environment for a tests/run.sh child that runs under `selector` alone: the caller's own selector
    and test group are dropped so they cannot narrow the child's run."""
    def build(selector, extra_env=None):
        env = os.environ.copy()
        env.pop("CODETEAM_RIT_SELECTOR", None)
        env.pop("CODETEAM_TEST_GROUP", None)
        env.update(extra_env or {})
        env["CODETEAM_RIT_SELECTOR"] = selector
        return env
    return build


@pytest.fixture(scope="module")
def shared_run_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("shared-selector")


@pytest.fixture(scope="module")
def shared_run_env(shared_run_dir):
    """Return make_env(log_dir): the env entries that make every Python a run.sh child starts with site enabled (not
    -I or -S) append its sys.orig_argv to log_dir/python-starts.log, so a test can see which case bodies started."""
    # site imports usercustomize from sys.path, so putting shared_run_dir first on PYTHONPATH loads this one.
    (shared_run_dir / "usercustomize.py").write_text('''import os
import sys
with open(os.environ["CASE_PY_LOG"], "a") as log:
    log.write(repr(sys.orig_argv) + "\\n")
''')
    def make_env(log_dir):
        pythonpath = str(shared_run_dir)
        if os.environ.get("PYTHONPATH"):
            pythonpath += os.pathsep + os.environ["PYTHONPATH"]
        return {"PYTHONPATH": pythonpath, "CASE_PY_LOG": str(log_dir / "python-starts.log")}
    return make_env


@pytest.fixture(scope="session")
def run_with_selector(selector_env):
    def run(selector, extra_env=None):
        return subprocess.run(["bash", str(ROOT / "tests" / "run.sh")], env=selector_env(selector, extra_env),
                              capture_output=True, text=True)
    return run


@pytest.fixture(scope="module")
def shared_run(request, run_with_selector, shared_run_dir, shared_run_env):
    child = subprocess.Popen(["true"])
    child.wait()
    with pytest.raises(ProcessLookupError):
        os.kill(child.pid, 0)
    scratchpad = ROOT / "scratchpad"
    scratchpad.mkdir(exist_ok=True)
    dead_dirs = [scratchpad / f"{prefix}-{child.pid}" for prefix in ("tests", "fake-zone")]
    created = []
    try:
        for path in dead_dirs:
            path.mkdir()
            created.append(path)
        result = run_with_selector(request.module.SELECTOR, shared_run_env(shared_run_dir))
        starts = [ast.literal_eval(line) for line in (shared_run_dir / "python-starts.log").read_text().splitlines()]
        yield result, starts, dead_dirs
    finally:
        for path in created:
            if path.exists():
                shutil.rmtree(path)


@pytest.fixture
def sweep_quiet_team(monkeypatch, tmp_path):
    """Scrub the environment, give git a tmp HOME and commits 7 hours old, and init `repo` with one empty commit on
    main. Return build(v55), which writes the team manifest and returns repo, root, manifest and `old`."""
    home = tmp_path / "home"
    home.mkdir()
    old = time.time() - 7 * 3600
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_")) or key == "SSH_AUTH_SOCK":
            monkeypatch.delenv(key)
    for key, value in {
        "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
        "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_AUTHOR_DATE": str(int(old)), "GIT_COMMITTER_DATE": str(int(old)),
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    root = tmp_path / "team"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                    "commit", "-q", "--allow-empty", "-m", "base"], check=True)

    def build(v55: bool) -> SimpleNamespace:
        manifest = tmp_path / "team.toml"
        manifest.write_text(f'product = "p"\nrepo = "{repo}"\nbase = "main"\nworktree_root = "{root}"\n'
                            '[[lanes]]\nname = "data"\n' +
                            ('[land]\nenabled = true\nv55 = true\n' if v55 else ''))
        return SimpleNamespace(repo=repo, root=root, manifest=manifest, old=old)
    return build


@pytest.fixture
def plan_check_sandbox(tmp_path):
    """An empty `tree` folder with an environment cut off from the caller's: CODETEAM_, HERDR_ and GIT_ variables
    dropped, a tmp HOME, its own git identity, and no system or global git config. `run(*args)` runs a
    command in the tree and returns its stdout; `plan_check(files, record, land="")` writes the plan record naming
    `files`, the work order record (`record` plus the tree), and a v5.5 manifest with `land` added to its [land]
    table, runs bin/codeteam plan-check on it, and returns (result, team folder)."""
    tree = tmp_path / "repo"
    tree.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(
        HOME=str(home), CODETEAM_HOME=str(home / "codeteam"), SSH_AUTH_SOCK=str(tmp_path / "dummy.sock"),
        GIT_SSH_COMMAND="codeteam-own timeout -o BatchMode=yes", GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="Test User", GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Test User", GIT_COMMITTER_EMAIL="test@example.invalid",
    )

    def run(*args):
        return subprocess.run(args, cwd=tree, env=env, check=True, capture_output=True, text=True).stdout.strip()

    def plan_check(files, record, land=""):
        (tree / ".test-record-preflight-plan.jsonl").write_text(
            json.dumps({"time": "2026-01-02T03:04:05+00:00", "files": files}) + "\n"
        )
        team = tmp_path / "team"
        wo_dir = team / "land/wo"
        wo_dir.mkdir(parents=True)
        (wo_dir / "job.json").write_text(json.dumps({"tree": str(tree), **record}))
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'product = "test"\nrepo = {json.dumps(str(tree))}\nbase = "base"\n'
            f'worktree_root = {json.dumps(str(team))}\n[land]\nv55 = true\n' + land
        )
        coordinator = tmp_path / "coordinator"
        coordinator.mkdir()
        result = subprocess.run(
            [sys.executable, str(ROOT / "bin/codeteam"), "plan-check", str(manifest), "job"],
            cwd=coordinator, env=env, capture_output=True, text=True,
        )
        return result, team

    return SimpleNamespace(tree=tree, run=run, plan_check=plan_check)


@pytest.fixture(scope="module")
def manifest_history_check(request, tmp_path_factory):
    """Write one manifest per row of the test module's MANIFEST_HISTORY_CASES ((name, history line, bad); a None
    history line writes `land = "x"`), run bin/codeteam-check-manifests' main once over them with a scrubbed
    environment, and return (exit code, printed lines)."""
    tmp_path = tmp_path_factory.mktemp("manifest_history")
    repo = tmp_path / "repo"
    repo.mkdir()
    manifests = tmp_path / "manifests"
    manifests.mkdir()
    for name, land, _ in request.module.MANIFEST_HISTORY_CASES:
        (manifests / f"{name}.toml").write_text(
            'product = "scratch"\n'
            f'repo = {json.dumps(str(repo))}\n'
            'base = "main"\n'
            'integration = "integration"\n'
            f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
            + ('land = "x"\n' if land is None else "")
            + '[[lanes]]\nname = "A"\npath = "A"\n'
            + ('' if land is None else '[land]\ncheck = ""\ngates = ""\nseed_index = false\nnotify = "true"\n' + land)
        )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
        env.pop(name, None)
    if "herdr" in env.get("SSH_AUTH_SOCK", ""):
        env.pop("SSH_AUTH_SOCK")
    env["HOME"] = str(tmp_path)
    loader = importlib.machinery.SourceFileLoader(
        "check_manifests_history", str(ROOT / "bin" / "codeteam-check-manifests"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    checker = importlib.util.module_from_spec(spec)
    output = io.StringIO()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        with patch.dict(os.environ, env, clear=True), patch.dict(sys.modules, {loader.name: checker}):
            with redirect_stdout(output):
                loader.exec_module(checker)
                code = checker.main([str(manifests)])
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
    return code, output.getvalue().splitlines()


@pytest.fixture
def v55_zone_team(runtime_codeteam, monkeypatch, tmp_path):
    """A real Team on a v5.5 landing manifest with one zone-folder lane, `runtime` (path runtime/), on a tmp git repo
    whose `main` holds runtime/. The environment is cut off from the caller's: CODETEAM_, HERDR_, GIT_ and JJ_
    variables dropped, HOME (so Path.home()) and CODETEAM_CLAUDE_JSON (`{}`) in tmp, no system or global git config,
    and stubs first on PATH for the machine's programs: `tmutil` does nothing (make_session_folders' Time Machine
    exclusion), `pgrep` finds no process (session_live), and `open` and `osascript` (open_terminal, osa) only append
    their name and argv as one line to `programs`, so no Terminal window opens and no session starts. claude_source
    has agents/. Returns team, root, home, programs, zone (root/zwt/runtime, not created) and workspace(ours), which
    makes zone a ccwuji zone folder shape (a .git file) holding codeteam's .claude when ours.
    Init prerequisites and tool stubs are under tmp_path; generator, codegraph and land logs are returned.
    """
    home, stubs, template = tmp_path / "home", tmp_path / "stubs", tmp_path / "git-template"
    for folder in (home, stubs, template, tmp_path / "claude-source" / "agents"):
        folder.mkdir(parents=True)
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_", "JJ_")) or key == "SSH_AUTH_SOCK":
            monkeypatch.delenv(key)
    land_log = tmp_path / "land.log"
    land = stubs / "land"
    land.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> {shlex.quote(str(land_log))}\n')
    land.chmod(0o755)
    monkeypatch.setenv("CODETEAM_LAND", str(land))
    monkeypatch.setenv("HERDR_PLUGIN_CONFIG_DIR", str(tmp_path / "herdr-config"))
    programs = tmp_path / "programs.log"
    logged = f'#!/bin/sh\necho "$(basename "$0") $*" >> {shlex.quote(str(programs))}\nexit 0\n'
    for name, body in {"tmutil": "#!/bin/sh\nexit 0\n", "pgrep": "#!/bin/sh\nexit 1\n",
                       "open": logged, "osascript": logged}.items():
        (stubs / name).write_text(body)
        (stubs / name).chmod(0o755)
    (tmp_path / "claude.json").write_text("{}")
    for key, value in {
        "HOME": str(home), "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}", "XDG_CONFIG_HOME": str(home),
        "CODETEAM_CLAUDE_JSON": str(tmp_path / "claude.json"), "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TEMPLATE_DIR": str(template), "GIT_CEILING_DIRECTORIES": str(tmp_path),
        "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }.items():
        monkeypatch.setenv(key, value)
    repo, root = tmp_path / "repo", tmp_path / "team"
    (repo / "runtime").mkdir(parents=True)
    (repo / "runtime" / "README").write_text("runtime\n")
    for argv in (["init", "-q", "-b", "main"], ["add", "runtime"], ["commit", "-q", "-m", "base"]):
        subprocess.run(["git", "-C", str(repo), *argv], check=True)
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", str(origin)], check=True)
    (tmp_path / "MISSION.md").write_text("A test mission.\n")
    (home / ".claude").mkdir()
    (home / ".claude" / "settings.json").write_text(json.dumps({
        "permissions": {"allow": ["mcp__plugin_mootx01_memory__moot_memory_search"], "ask": []}}))
    generator_log, codegraph_log = tmp_path / "generator.log", tmp_path / "codegraph.log"
    generator = home / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
    generator.parent.mkdir(parents=True)
    generator.write_text("import json, sys\nfrom pathlib import Path\n"
                         f"with Path({str(generator_log)!r}).open('a') as f:\n"
                         "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n")
    codegraph = stubs / "codegraph"
    codegraph.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> {shlex.quote(str(codegraph_log))}\n')
    codegraph.chmod(0o755)
    gh = stubs / "gh"
    gh.write_text("#!/bin/sh\nexit 0\n")
    gh.chmod(0o755)
    monkeypatch.setenv("CODETEAM_GH", str(gh))
    monkeypatch.setenv("CODETEAM_CODEGRAPH", str(stubs / "codegraph"))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "p"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
                        f'worktree_root = {json.dumps(str(root))}\n'
                        f'mission = {json.dumps(str(tmp_path / "MISSION.md"))}\n'
                        f'claude_source = {json.dumps(str(tmp_path / "claude-source"))}\n'
                        '[[lanes]]\nname = "runtime"\npath = "runtime"\n[land]\nenabled = true\nv55 = true\n')
    zone = root / "zwt" / "runtime"

    def workspace(ours):
        zone.mkdir(parents=True)
        (zone / ".git").write_text(f"gitdir: {repo / '.git' / 'worktrees' / 'runtime'}\n")
        if ours:
            (zone / ".claude").mkdir()
            (zone / ".claude" / ".gitignore").write_text("*\n")

    return SimpleNamespace(team=runtime_codeteam.Team(manifest), root=root, home=home, programs=programs, zone=zone,
                           workspace=workspace, generator_log=generator_log, codegraph_log=codegraph_log,
                           land_log=land_log)


@pytest.fixture
def v55_token():
    def token(pid):
        return subprocess.run(
            ["ps", "-o", "lstart=", "-p", str(pid)],
            env={**os.environ, "LC_ALL": "C", "TZ": "UTC0"},
            text=True, capture_output=True, check=True,
        ).stdout.strip()
    return token


@pytest.fixture
def v55_typed_lines():
    def wait(path, prefix):
        deadline = time.monotonic() + 10
        while True:
            lines = path.read_text().splitlines()
            if any(line.startswith(prefix) for line in lines) or time.monotonic() >= deadline:
                return lines
            time.sleep(0.05)
    return wait


@pytest.fixture
def v55_owner_child(tmp_path):
    process = subprocess.Popen(["sleep", "300"], cwd=tmp_path)
    yield process
    if process.poll() is None:
        process.terminate()
    process.wait()


@pytest.fixture
def v55_owner_pane(runtime_codeteam, v55_zone_team, monkeypatch, tmp_path, request):
    monkeypatch.setattr(runtime_codeteam, "TMUX_SOCKET", "owner-gate-" + uuid.uuid4().hex)
    monkeypatch.setattr(runtime_codeteam, "TMUX", "/opt/homebrew/bin/tmux")
    t = v55_zone_team.team
    t.home.mkdir(parents=True, exist_ok=True)
    team = {"lanes": {"runtime": {"path": "runtime"}}}
    t.team_file.write_text(json.dumps(team))
    typed = tmp_path / "runtime.typed"
    command = shlex.join([sys.executable, str(ROOT / "tests/runtime/claude-fake"),
                          "runtime", str(tmp_path / "transcript")])
    if getattr(request, "param", "direct") == "parent":
        command += "; true"
    socket_path = None
    try:
        result = runtime_codeteam.tmux("new-session", "-d", "-s", "owner", "-n", "Coord-runtime", command)
        assert result.returncode == 0, result.stderr
        socket = runtime_codeteam.tmux("display-message", "-p", "-t", "=owner:0", "#{socket_path}")
        assert socket.returncode == 0 and socket.stdout.strip()
        socket_path = Path(socket.stdout.strip())
        pid = int(runtime_codeteam.tmux("display-message", "-p", "-t", "=owner:0", "#{pane_pid}").stdout)
        deadline = time.monotonic() + 10
        while not typed.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert typed.exists()
        yield t, team, pid, typed
    finally:
        runtime_codeteam.tmux("kill-server")
        if socket_path is not None:
            socket_path.unlink(missing_ok=True)


@pytest.fixture
def v55_no_tmux(runtime_codeteam, v55_zone_team, monkeypatch, tmp_path):
    runtime_codeteam._rt()
    monkeypatch.setenv("PATH", str(tmp_path / "stubs") + os.pathsep + os.environ["PATH"])
    monkeypatch.setattr(runtime_codeteam, "TMUX", "/opt/homebrew/bin/tmux")
    monkeypatch.setattr(runtime_codeteam, "TMUX_SOCKET", "owner-gate-absent-" + uuid.uuid4().hex)
    t = v55_zone_team.team
    t.home.mkdir(parents=True, exist_ok=True)
    team = {"lanes": {"runtime": {"path": "runtime"}}}
    t.team_file.write_text(json.dumps(team))
    return t, team


@pytest.fixture
def home_paths_team(v55_zone_team, runtime_codeteam, load_session_module, monkeypatch, tmp_path, request):
    """A real Team whose manifest paths are all `~/...`, under a HOME of its own in /private/tmp (removed at teardown),
    with TOOL_DIR and the tool paths in that home and AUTO_MODE_ENVIRONMENT rebuilt from them. Returns team, home,
    tools (the TOOL_DIR) and lanes (discover_lanes' result, also written to the team file)."""
    temporary_home =tempfile.TemporaryDirectory(prefix="home-paths-", dir="/private/tmp")
    request.addfinalizer(temporary_home.cleanup)
    home = Path(temporary_home.name)
    monkeypatch.setenv("HOME", str(home))
    (home / "devlop").mkdir()
    (home / "devlop" / "repo").symlink_to(tmp_path / "repo", target_is_directory=True)
    (home / "claude-source").symlink_to(tmp_path / "claude-source", target_is_directory=True)
    manifest = home / "team.toml"
    manifest.write_text(
        'product = "p"\nrepo = "~/devlop/repo"\nbase = "main"\n'
        'worktree_root = "~/devlop/team-p"\nclaude_source = "~/claude-source"\n'
        '[[assistants]]\nname = "helper"\nhome = "~/helper"\n'
        '[[lanes]]\nname = "runtime"\npath = "runtime"\nrepo = "~/devlop/repo"\nref = "main"\nworkdir = "~/lane-cwd"\n'
        '[env]\nRUSTC_WRAPPER = "~/bin/wrapper"\n'
        '[land]\nenabled = true\nv55 = true\n'
    )
    tools = home / "tools"
    (tools / "bin").mkdir(parents=True)
    (tools / "bin" / "codeteam-land").symlink_to(ROOT / "bin" / "codeteam-land")
    (tools / "share").symlink_to(ROOT / "share", target_is_directory=True)   # history_problem imports from it
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", tools)
    monkeypatch.setattr(runtime_codeteam, "TOOL", tools / "bin" / "codeteam")
    monkeypatch.setattr(runtime_codeteam, "MCP_FILE", tools / "mcp.json")
    monkeypatch.setattr(runtime_codeteam, "CLAUDE_BIN", str(home / "bin" / "claude"))
    constants = load_session_module("launch/_constants", runtime_codeteam)
    monkeypatch.setattr(runtime_codeteam, "AUTO_MODE_ENVIRONMENT", constants.AUTO_MODE_ENVIRONMENT)
    team = runtime_codeteam.Team("~/team.toml")
    (team.home / "launch").mkdir(parents=True)
    lanes = runtime_codeteam.discover_lanes(team, team.base)
    team.team_file.write_text(json.dumps({"lanes": lanes}))
    return SimpleNamespace(team=team, home=home, tools=tools, lanes=lanes)


@pytest.fixture
def team(tmp_path):
    """The team object the launch and session-env code reads, rooted in tmp_path with an empty manifest."""
    (tmp_path / "launch").mkdir()
    return SimpleNamespace(
        isolate=False, m={}, home=tmp_path, root=tmp_path,
        team_file=tmp_path / "team.json", manifest=tmp_path / "team.toml", env={},
        ledger=lambda n: tmp_path / "ledger" / n, compact_window_of=lambda n: None,
        effort_of=lambda n: None, lane_dir=lambda n: tmp_path, cmd=lambda v: f"codeteam {v}",
        expand=lambda v: v, scratchpad=lambda n: tmp_path / "scratch" / n, ex_wt=lambda: tmp_path,
    )


@pytest.fixture
def set_manifest():
    """Return set_manifest(team, manifest), which sets team.m and writes the manifest's [land] table to team.manifest."""
    def write(team, manifest):
        team.m = manifest
        land = manifest.get("land")
        text = "" if land is None else "[land]\n" + "".join(
            f"{key} = {json.dumps(value)}\n" for key, value in land.items()
        )
        team.manifest.write_text(text)
    return write


@pytest.fixture
def calls(runtime_codeteam, monkeypatch):
    """Replace codeteam's subprocess.run with one that succeeds and records each argv; return the recorded list."""
    recorded = []

    def run(argv, **kwargs):
        recorded.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(runtime_codeteam.subprocess, "run", run)
    return recorded


@pytest.fixture
def launch():
    """Return launch(runtime_codeteam, team), which writes orc's launch script and returns its text."""
    def write(runtime_codeteam, team):
        return runtime_codeteam.write_launch_script(
            team, "orc", team.root, "Orc-Test", "", team.root / "role.md", "", "model", "sid", False,
        ).read_text()
    return write


# Remove legacy, unqualified names left by other test fixtures. The package itself has no global session.
_GUARD_MODULES = ("lane_walls", "lane_own_owns", "zone_guard_own_name", "strip_prefix", "joined_line")


def _drop_guard_modules(drop):
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in _GUARD_MODULES:
            drop(name)


@pytest.fixture
def guard(monkeypatch, tmp_path):
    """A team-x home with lanes AKit and BKit and a fresh session for lane AKit on every call. Yields decide, mode_pretool, home, a (AKit's app folder),
    b (BKit's), outside, allow_file (team/guard-allow.toml, not created) and make_production(), which creates
    home/devlop/codeteam with an empty .git folder and returns it."""
    home = tmp_path.resolve()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_file = team / "team/team.json"
    team_file.parent.mkdir(parents=True)
    team_file.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    a = wt / "packages/kits/AKit/app"
    b = wt / "packages/kits/BKit/app"
    outside = home / "devlop/outside"
    for folder in (a, b, outside / "w", outside / "r/sub"):
        folder.mkdir(parents=True)
    (outside / "r/package.json").write_text("{}")
    monkeypatch.setenv("CODETEAM_ZONE", "packages/kits/AKit")
    monkeypatch.setenv("CODETEAM_SESSION", "AKit")
    monkeypatch.setenv("CODETEAM_SWT", str(wt))
    monkeypatch.setenv("CODETEAM_HOME", str(wt))
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    from dan.hooks.zone_guard.decide import decide
    from dan.hooks.zone_guard.mode_pretool import mode_pretool
    _drop_guard_modules(partial(monkeypatch.delitem, sys.modules))

    def make_production():
        production = home / "devlop/codeteam"
        (production / ".git").mkdir(parents=True, exist_ok=True)
        return production

    def pretool(*args):
        ctx = guard_context(home)
        fixture.files = ctx.ports.files
        return mode_pretool(ctx, *args)

    fixture = SimpleNamespace(
        decide=lambda *args: decide(guard_context(home), *args),
        mode_pretool=pretool,
        home=home, a=a, b=b, outside=outside, allow_file=team / "team/guard-allow.toml",
        make_production=make_production,
    )
    yield fixture
    _drop_guard_modules(lambda name: sys.modules.pop(name, None))


@pytest.fixture
def shell_expansion(tmp_path):
    """Check fixture expansion independently of the guard, without running a shell."""
    def expand(pattern):
        from pathlib import PurePath
        from dan.testing.hooks import tree_inputs
        if "**" not in pattern:
            return tree_inputs(Path(pattern).parents[1])["ports"].files.glob(pattern)
        files = tree_inputs(tmp_path)["ports"].files
        return [str(PurePath(top) / name) for top, _, names in files.walk(tmp_path)
                for name in names if (PurePath(top) / name).full_match(pattern)]
    return expand


@pytest.fixture
def pinned_git(tmp_path):
    """Return git(cwd, *args), which runs git with nothing from the user's or the system's setup and returns its
    stdout. The environment is built at each call, so a test may change os.environ after asking for the fixture."""
    pins = tmp_path / "pinned-git"
    home, xdg, template = pins / "home", pins / "xdg", pins / "template"
    for folder in (home, xdg, template):
        folder.mkdir(parents=True)

    def git(cwd, *args):
        # Every GIT_* goes: GIT_CONFIG_GLOBAL, GIT_CONFIG_COUNT/KEY/VALUE or GIT_DIR from the outer run would
        # bring the user's signing, hooks or repository in.
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(
            # ~/.gitconfig and $XDG_CONFIG_HOME/git/config carry commit.gpgsign and core.hooksPath.
            HOME=str(home), XDG_CONFIG_HOME=str(xdg),
            # The system gitconfig can set the same.
            GIT_CONFIG_NOSYSTEM="1",
            # git init copies hooks from the template folder; an empty one copies none.
            GIT_TEMPLATE_DIR=str(template),
            # A fixed identity keeps commits from depending on git's guess from the OS user and host.
            GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
        )
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=env).stdout
    return git


@pytest.fixture
def jin_team(runtime_codeteam, tmp_path, monkeypatch, pinned_git):
    """Build a real ccjin team on a scratch git repository with isolated session environment."""
    def build(lanes, records, ccjin=True):
        home, stubs, template = (tmp_path / n for n in ("home", "stubs", "git-template"))
        for folder in (home, stubs, template, tmp_path / "claude-source" / "agents"):
            folder.mkdir(parents=True)
        for key in list(os.environ):
            if key.startswith(("CODETEAM_", "HERDR_", "GIT_", "JJ_")) or key == "SSH_AUTH_SOCK":
                monkeypatch.delenv(key)
        for name, code in (("tmutil", 0), ("pgrep", 1), ("open", 0), ("osascript", 0)):
            stub = stubs / name
            stub.write_text(f"#!/bin/sh\nexit {code}\n")
            stub.chmod(0o755)
        (tmp_path / "claude.json").write_text("{}")
        for key, value in {
            "HOME": str(home), "XDG_CONFIG_HOME": str(home), "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}",
            "CODETEAM_CLAUDE_JSON": str(tmp_path / "claude.json"), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TEMPLATE_DIR": str(template),
            "GIT_CEILING_DIRECTORIES": str(tmp_path),
        }.items():
            monkeypatch.setenv(key, value)
        repo = tmp_path / "repo"
        for path in ("crates/cli/README", "crates/gitio/README", "bin/x"):
            file = repo / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("scratch\n")
        for args in (("init", "-q", "-b", "main"), ("add", "."), ("commit", "-q", "-m", "base")):
            pinned_git(repo, *args)
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'product = "p"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
            f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
            f'claude_source = {json.dumps(str(tmp_path / "claude-source"))}\n'
            + lanes + '\n[land]\nenabled = true\nv55 = true\n'
            + ('root_files = ["jin.toml"]\n' if ccjin else '')
        )
        team = runtime_codeteam.Team(manifest)
        team.home.mkdir(parents=True)
        data = {"lanes": records}
        team.team_file.write_text(json.dumps(data))
        return team, data
    return build


@pytest.fixture
def fake_codegraph(monkeypatch, runtime_codeteam):
    replies = {
        ("codegraph", "status"): (0, '{"initialized": true, "index": {"state": "complete"}}'),
        ("codegraph", "node"): (0, "- `alpha` (function) (x) -> int — :4\n"),
        ("codegraph", "callers"): (0, '{"callers": [{"name": "beta", "filePath": "caller.py", "startLine": 8}]}'),
        ("codegraph", "impact"): (0, '{"targets": [], "affected": [{"name": "gamma", "filePath": "impact.py", "startLine": 12}]}'),
        ("codegraph", "affected"): (0, '{"affectedTests": ["tests/test_alpha.py"]}'),
    }

    def run(argv, **kwargs):
        code, out = replies[tuple(argv[:2])]
        return SimpleNamespace(returncode=code, stdout=out, stderr="")

    monkeypatch.setattr(runtime_codeteam, "subprocess", SimpleNamespace(run=run))
    return replies


@pytest.fixture
def preflight_cli_tree(tmp_path):
    """Return (tree, record): tmp_path/tree with an index file in .codegraph, and the plan record path in it."""
    tree = tmp_path / "tree"
    (tree / ".codegraph").mkdir(parents=True)
    (tree / ".codegraph" / "codegraph.db").touch()
    return tree, tree / ".test-record-preflight-plan.jsonl"


@pytest.fixture
def role_team(runtime_codeteam, tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
    root = Path("/fixture/team")
    return SimpleNamespace(
        m={}, home=tmp_path, root=root, repo=root, manifest=Path("/fixture/team.toml"),
        product="example", title="Example", base="main", integration="integration", exchange="exchange",
        general=root / "general", lab=False, builder="Nagatha", guard="Kong", guard_per="push",
        target="main", backup=False, batch=0, local_only=False,
        assistants={"Designer": {"role": "designer"}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [], tier_of=lambda name: None,
        staff=lambda: ["orc", "Designer"],
    )


@pytest.fixture
def v55_history_role(runtime_codeteam, role_team):
    def render(role, history):
        role_team.m = {"land": {"enabled": True, "v55": True}}
        if history:
            role_team.m["land"]["history"] = history
        values = {
            **runtime_codeteam.common_values(role_team), "lane": "cli", "coord": "Simms-cli",
            "job": "Own cli", "cwd": "/fixture/team", "walls": "Files under `cli`",
            "guide": "/fixture/team/guide.md", "ledger": "/fixture/team/ledger/cli",
            "lane_channel": "/fixture/team/cli.log", "name": role.capitalize(),
            "channel": f"/fixture/team/{role.capitalize()}",
        }
        template = ROOT / "roles" / ("zone-v55.md" if role == "zone" else f"assistants/{role}-v55.md")
        return runtime_codeteam.render(template.read_text(), values)
    return render


@pytest.fixture
def watch_transcript(tmp_path):
    """Build helper, child and session transcripts for watch-agent tests."""
    subagents = tmp_path / ".claude/projects/project/session/subagents"
    subagents.mkdir(parents=True)
    path = subagents / "agent-parent123.jsonl"
    t1, t2, t3 = (f"2026-01-01T00:00:0{n}.000Z" for n in (1, 2, 3))

    def record(kind, timestamp=t1, agent="parent123", **extra):
        return {"type": kind, "timestamp": timestamp, "agentId": agent, "isSidechain": True, **extra}

    def message(role, content, timestamp=t1, stop=None):
        msg = {"role": role, "content": content}
        if stop:
            msg["stop_reason"] = stop
        return record(role, timestamp, message=msg)

    def tool(name, inputs, timestamp=t1, tool_id="toolu_X"):
        return message("assistant", [{"type": "tool_use", "id": tool_id, "name": name, "input": inputs}],
                       timestamp, "tool_use")

    def result(text="done", timestamp=t2, tool_id="toolu_X"):
        return message("user", [{"type": "tool_result", "tool_use_id": tool_id, "content": text}], timestamp)

    def answer(timestamp=t3):
        return message("assistant", [{"type": "text", "text": "done"}], timestamp, "end_turn")

    def write(file, rows):
        file.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def build(case):
        meta, session, child = {}, [], []
        command = tool("Bash", {"command": "echo hello"})
        ticket = "20261202-150344-abcdef"
        rows = [command]
        if case in ("handback", "finished-handback"):
            rows = [tool("SubagentHandback", {"message": "done"}, tool_id="toolu_H"),
                    result(tool_id="toolu_H")]
        elif case == "answer":
            rows = [answer()]
        elif case == "prompt-text":
            rows = [message("user", [{"type": "text", "text": "Use SubagentHandback when done"}])]
        elif case == "retry":
            rows = [command, result(), record("api-request", t3, params={"model": "claude-opus-5-5"})]
        elif case == "ticket":
            rows = [tool("Bash", {"command": f"zone-tool job wait {ticket}"})]
        elif case in ("child-retry", "child-answer"):
            rows = [tool("Agent", {"prompt": "work"}, tool_id="toolu_A")]
            if case == "child-answer":
                rows += [result(tool_id="toolu_A"), answer()]
                child = [tool("Bash", {"command": "make"})]
                child[0]["agentId"] = "child456"
            else:
                child = [record("api-request", t2, agent="child456", params={"model": "claude-opus-5-5"})]
        elif case in ("background", "background-completed", "background-notice"):
            output = tmp_path / "tasks" / "bopk012pa.output"
            output.parent.mkdir()
            output.write_text(f"QUEUED\nWAITING: zone-tool job wait {ticket}\n")
            rows = [tool("Bash", {"command": "make test", "run_in_background": True}),
                    result(f"Command running in background with ID: bopk012pa. Output is being written to: {output}"),
                    answer()]
            if case == "background-completed":
                rows.append(record("attachment", t3, attachment={"type": "queued_command", "prompt":
                    f"<task-notification>\n<task-id>bopk012pa</task-id>\n<tool-use-id>toolu_X</tool-use-id>\n"
                    f"<output-file>{output}</output-file>\n<status>completed</status>"}))
            if case == "background-notice":
                rows.insert(2, message("user", "[SYSTEM NOTIFICATION - NOT USER INPUT]\n<task-notification>\n"
                                       "<task-id>bopk012pa</task-id>\n<tool-use-id>toolu_X</tool-use-id>\n"
                                       "<status>completed</status>\n</task-notification>", t2))
        elif case in ("interrupt-list", "interrupt-text"):
            content = ([{"type": "text", "text": "[Request interrupted by user for tool use]"}]
                       if case == "interrupt-list" else "[Request interrupted by user]")
            rows = [message("user", content, t2)]
        elif case in ("taskstop", "taskstop-other"):
            target = "parent123" if case == "taskstop" else "other789"
            session = [tool("TaskStop", {"task_id": target}, t2, "toolu_S")]
        elif case in ("startup", "resume", "compact"):
            session = [record("attachment", t3, attachment={"type": "hook_success", "hookEvent": "SessionStart",
                       "hookName": f"SessionStart:{case}", "content": "started"})]
            rows = [message("user", [{"type": "text", "text": "hello"}])]
        elif case == "quiet":
            rows = [command, result()]
        if case in ("finished", "finished-handback"):
            meta["finished"] = True
        write(path, rows)
        path.with_name("agent-parent123.meta.json").write_text(json.dumps(meta))
        write(subagents.parent.with_suffix(".jsonl"), session)
        if child:
            write(subagents / "agent-child456.jsonl", child)
            (subagents / "agent-child456.meta.json").write_text(json.dumps({
                "agentType": "port-coder-1", "description": "work", "toolUseId": "toolu_A",
                "spawnDepth": 2, "parentAgentId": "parent123"}))
        return path

    def load():
        loader = importlib.machinery.SourceFileLoader("watch_agent_states", str(ROOT / "bin/watch-agent"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        previous = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        return module

    return SimpleNamespace(build=build, load=load, path=path)


@pytest.fixture
def session_team(watch_transcript, monkeypatch, tmp_path):
    """build(root) -> (module, view, team folder): one team t (seats lane=session, orc=other) under a codeteam home at
    tmp_path, and watch-agent with herdr faked; view.state picks what herdr answers. root: "set" (worktree_root given),
    "default" (none, so v1's ~/devlop/<product>-team) or "unset" (no CODETEAM_HOME: the home is the checkout holding
    seat_of.py, injected as tmp_path)."""

    def build(root):
        monkeypatch.setenv("HOME", str(tmp_path))
        (tmp_path / "teams").mkdir()
        # With no worktree_root a manifest's root is v1's default, ~/devlop/<product>-team.
        team_root = tmp_path / "devlop" / "t-team" if root == "default" else tmp_path / "root"
        (tmp_path / "teams" / "t.toml").write_text(
            ("" if root == "default" else f'worktree_root = "{team_root}"\n') +
            'product = "t"\n[v2]\nherdr_session = "test-herdr"\n')
        state = team_root / "team" / "v2" / "state.json"
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps({"lane": {"sid": "session"}, "orc": {"sid": "other"}}))
        module = watch_transcript.load()
        if root == "unset":
            monkeypatch.delenv("CODETEAM_HOME", raising=False)
            monkeypatch.setitem(module.seat_of.__globals__, "__file__",
                                str(tmp_path / "bin" / "land_v55" / "session" / "watch_agent" / "seat_of.py"))
        else:
            monkeypatch.setenv("CODETEAM_HOME", str(tmp_path))
        from dan.model.errors import HerdrError as herdr_error
        view = SimpleNamespace(now=0, state="")

        def panes(workspace):
            if view.state in ("empty", "no-reply"):
                return []
            result = [{"label": "t-orc", "pane_id": "orc", "agent": "t-orc"}]
            if view.state == "absent":
                result.append({"label": "t-lane", "pane_id": "lane", "agent_status": "working"})
            elif view.state in ("live", "not-found"):
                result.append({"label": "t-lane", "pane_id": "lane", "agent": "t-lane"})
            return result

        def agent_get(pane_id):
            if view.state == "not-found" and pane_id == "lane":
                raise herdr_error("agent_not_found", "no agent in pane lane")
            return {"name": f"t-{pane_id}", "agent_status": "working"}

        # An empty {} reply makes every herdr list come back empty: no workspace, no panes.
        herdr = SimpleNamespace(server_running=lambda: view.state != "down",
                                workspaces=lambda: [] if view.state == "no-reply" else [{"label": "t", "workspace_id": "w1"}],
                                panes=panes, agent_get=agent_get)
        monkeypatch.setattr(module, "herdr_of", lambda session: herdr)
        monkeypatch.setattr(module, "time", SimpleNamespace(time=lambda: view.now))
        return module, view, team_root / "team"

    return build


def guard_context(home):
    from dan.hooks.session import Session
    from dan.testing.hooks import tree_inputs

    ctx = Session(**tree_inputs(home, dict(os.environ)))
    ctx.stdout, ctx.stderr = sys.stdout, sys.stderr
    return ctx


@pytest.fixture
def session_for_guard(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    return guard_context


@pytest.fixture(autouse=True)
def hook_share(request, monkeypatch):
    if request.path.name.startswith("test_zone_guard_"):
        monkeypatch.syspath_prepend(str(ROOT / "zone"))
        monkeypatch.syspath_prepend(str(ROOT / "share"))


@pytest.fixture
def request_tree(hook_share):
    from dan.testing.request import Request
    from dan.testing.hooks import hook_inputs
    from dan.hooks.zone_guard.main import main
    from dan.hooks.session import Session
    from functools import partial
    from dan.zone.workspace import generated_key
    from dan.paths.walls import generated_crossing

    tree = Request()
    tree.ports.generated_key = partial(generated_key, files=tree.ports.files)
    tree.ports.generated_crossing = generated_crossing
    tree.ports.jin = tree.jin

    def event(mode, payload):
        inputs = hook_inputs(tree.env, json.dumps(payload), cwd=payload.get("cwd", tree.work))
        inputs["ports"] = tree.ports
        ctx = Session(**inputs)
        try:
            status = main(ctx, mode)
        except SystemExit as stop:
            status = stop.code
        if tree.files.exists(ctx.LOG):
            assert "error_fail_open" not in tree.files.read_text(ctx.LOG)
        return SimpleNamespace(returncode=status or 0, stdout=ctx.stdout.getvalue(), stderr=ctx.stderr.getvalue())

    tree.event = event
    return tree
