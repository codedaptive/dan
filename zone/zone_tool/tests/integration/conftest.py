"""Setup for zone-tool's integration tests.

Past 150 lines: this is the folder's one shared setup file (small-files rule 4), so every fixture here lives together.
"""
import errno
import fcntl
import importlib.machinery
import importlib.util
import json
import os
import shutil
import select
import subprocess
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

import zone_tool.start_runner
from zone_tool.tests.conftest import ROOT, run, scratch_env, write_tree


@pytest.fixture
def wuji_request(tmp_path, monkeypatch):
    """A real Wuji request folder in an isolated scratch git repository, made with the ccwuji on PATH."""
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    for key, value in {"HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
                       "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1"}.items():
        monkeypatch.setenv(key, value)
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\nroot_files = ["README"]\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    env = dict(os.environ)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", *map(str, args)], cwd=repo, env=env, check=True, capture_output=True, text=True)

    def wuji(*args, cwd=repo):
        return subprocess.run([str(binary), *map(str, args)], cwd=cwd, env=env, check=True,
                              capture_output=True, text=True)

    git("init", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    (repo / "pkg").mkdir()
    (repo / "docs").mkdir()
    (repo / "pkg/a.py").write_text("value = 1\n")
    (repo / "docs/guide.md").write_text("guide\n")
    (repo / "README").write_text("scratch\n")
    git("add", ".")
    git("commit", "-m", "initial")
    git("branch", "integration")
    git("init", "--bare", tmp_path / "origin.git")
    git("remote", "add", "origin", tmp_path / "origin.git")
    git("push", "-u", "origin", "main")
    wuji("init", "--actor", "t", "--origin", "main", "--integration", "integration", "--remote", "origin",
         "--zone", "pkg=pkg", "--root-file", "README")
    wuji("folder", "zone", "pkg", tmp_path / "zones/pkg", "--actor", "t")
    folder = tmp_path / "wo/pkg/r1"
    wuji("folder", "request", "pkg", "r1", folder, "--paths", "pkg", "--actor", "t")
    return SimpleNamespace(folder=folder, repo=repo, env=env, wuji=wuji)


@pytest.fixture(autouse=True)
def no_session_manifest(monkeypatch):
    """Drop the session's CODETEAM_MANIFEST, so in-process zone-tool calls do not take a ccjin team's branch from
    the team running the tests; a test that needs a team sets its own."""
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)


def _commit_tree(base, files):
    """base/wo/team holding files, committed with base as git's home; git's auto maintenance and gc are off, so no
    lock appears while a test copies it. Returns base."""
    repo = write_tree(base / "wo" / "team", files)
    env = scratch_env(base)
    for args in (("init", "-q"),
                 *(("config", "--local", key, value) for key, value in (
                     ("maintenance.auto", "false"), ("maintenance.autoDetach", "false"),
                     ("gc.auto", "0"), ("gc.autoDetach", "false"))),
                 ("add", "."), ("commit", "-qm", "initial")):
        run(["git", *args], repo, env, check=True)
    return base


@pytest.fixture(scope="session")
def jin_team_template(tmp_path_factory):
    """jin_team's committed request folder (wo/team) and its manifest (team.toml), built once; each test copies it."""
    base = _commit_tree(tmp_path_factory.mktemp("jin-team"), {
        "jin.toml": "# team root\n",
        "pkg/jin.toml": '''[[check]]
id = "pkg-type"
kind = "command"
level = "unit"
covers = ["."]
run = ["python3", "-B", "-c", "import ast; ast.parse(open('mod.py').read())"]

[[check]]
id = "pkg-test"
kind = "test"
runner = "pytest"
level = "unit"
covers = ["."]
run = ["python3", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]

[[check]]
id = "pkg-zone"
kind = "test"
runner = "pytest"
level = "zone"
covers = ["."]
run = ["python3", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]

[[check]]
id = "pkg-validation"
kind = "test"
runner = "pytest"
level = "validation"
covers = ["."]
run = ["python3", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]
''',
        "pkg/mod.py": "value = 1\n",
        "pkg/tests/test_mod.py": "from pathlib import Path\n\ndef test_value():\n    assert 'value = 1' in Path('mod.py').read_text()\n",
    })
    # pkg is a folder zone (its lane's path), so a run on it names the checks of pkg/jin.toml by id.
    (base / "team.toml").write_text('[land]\nroot_files = ["jin.toml", "validation"]\n[[lanes]]\nname = "pkg"\npath = "pkg"\n')
    return base


@pytest.fixture(scope="session")
def fake_team_template(tmp_path_factory):
    """The committed request folder (wo/team) fake_jin_team and fake_owns_team copy: the team root's jin.toml and
    pkg's."""
    return _commit_tree(tmp_path_factory.mktemp("fake-team"),
                        {"jin.toml": "# team root\n", "pkg/jin.toml": "# package checks\n"})


@pytest.fixture
def jin_team(tmp_path, jin_team_template):
    """A ccjin team in a request folder, with checks declared under pkg, a lane's path: CODETEAM_MANIFEST names a manifest whose
    [land] root_files list jin.toml, the team's marker. The test's own copy of jin_team_template (tmp_path/wo/team and
    tmp_path/team.toml), so no test sees another's edits or receipts."""
    binary = shutil.which("ccjin") or str(Path.home() / ".local/bin/ccjin")
    if not os.access(binary, os.X_OK):
        pytest.skip("ccjin is not installed")
    shutil.copytree(jin_team_template, tmp_path, symlinks=True, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("*.lock"))
    repo = tmp_path / "wo" / "team"
    env = scratch_env(tmp_path)
    env.update(ZONE_CCJIN=binary, CODETEAM_TEST_GROUP="unit", CODETEAM_ZONE="pkg",
               CODETEAM_MANIFEST=str(tmp_path / "team.toml"), PYTHONDONTWRITEBYTECODE="1",
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")

    def git(*args):
        return run(["git", *args], repo, env, check=True).stdout.strip()

    def jin(*args):
        return run([binary, *args], repo, env)

    def tool(*args):
        return run([str(ROOT / "bin/zone-tool"), *args], repo, env)

    return repo, env, tool, git, jin


@pytest.fixture
def fake_jin_team(tmp_path, request, fake_team_template):
    repo = shutil.copytree(fake_team_template / "wo", tmp_path / "wo", symlinks=True,
                           ignore=shutil.ignore_patterns("*.lock")) / "team"
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
    binary = tmp_path / "fake-ccjin"
    binary.write_text(getattr(request, "param", '''\
#!/usr/bin/env python3
import json
import sys
from pathlib import Path

args = sys.argv[1:]
# pkg is no zone (the manifest lists no lane), so test-one pkg is one command check: `run --json -- ... test-one pkg`.
if args[:3] == ["run", "--json", "--"] and args[-2:] == ["test-one", "pkg"]:
    counter = Path(__file__).with_name("run-count")
    answered = counter.exists()
    counter.write_text(str(int(counter.read_text()) + 1 if answered else 1))
    answer = {"checks": [{"id": "pkg-test", "kind": "test", "verdict": "proven",
                          "answered": answered, "receipt": "receipt", "ran_seconds": 0}],
              "exit": 0, "next": "", "saved": {"runs_made": int(not answered),
                                                 "runs_answered": int(answered)}}
else:
    raise SystemExit(f"unexpected ccjin arguments: {args}")
print(json.dumps(answer))
'''))
    binary.chmod(0o755)
    env = scratch_env(tmp_path)
    env.update(ZONE_CCJIN=str(binary), CODETEAM_TEST_GROUP="unit", CODETEAM_ZONE="pkg",
               CODETEAM_MANIFEST=str(manifest), CODETEAM_LEDGER_ROOT=str(tmp_path))

    def tool(*args):
        return run([str(ROOT / "bin/zone-tool"), *args], repo, env)

    tool.repo, tool.env = repo, env
    return tool, tmp_path / "ledger/reports/ccjin-runs.jsonl"


@pytest.fixture
def fake_owns_team(tmp_path, fake_team_template):
    def make(checks, group="unit", folder=False, proven=False, landing=False):
        repo = shutil.copytree(fake_team_template / "wo", tmp_path / "wo", symlinks=True,
                               ignore=shutil.ignore_patterns("*.lock")) / "team"
        manifest = tmp_path / "team.toml"
        manifest.write_text('[land]\nroot_files = ["jin.toml"]\n[[lanes]]\n'
                            'name = "zonetool"\npath = "."\nowns = ["zone", "bin"]\n'
                            + ("" if folder else "jin_checks = { " + ", ".join(
                                f"{level} = {json.dumps(ids)}" for level, ids in checks.items()) + " }\n"))
        binary = tmp_path / "fake-ccjin"
        binary.write_text('''\
#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
with Path(__file__).with_name("calls.jsonl").open("a") as log:
    log.write(json.dumps(args) + "\\n")
levels = {"typecheck": "unit", "zonetool-unit": "unit", "zonetool-zone": "zone",
          "zonetool-integration": "integration", "zonetool-validation": "validation",
          "pkg-test": "unit", "outside-unit": "unit"}
def check(name, verdict):
    return {"id": name, "kind": "command" if name == "typecheck" else "test",
            "level": levels[name], "verdict": verdict, "answered": os.environ.get("FAKE_PROVEN") == "1",
            "receipt": "receipt", "ran_seconds": 0}
verb = args[0]
if verb == "proven":
    checks = [check(name, "failed" if name == "outside-unit" else "proven") for name in levels]
else:
    words = [word for word in args[1:] if word in levels]
    if "pkg" in args:
        words = ["pkg-test"]
    elif "." in args or "./" in args:
        words = ["typecheck", "zonetool-unit", "zonetool-zone", "zonetool-integration", "outside-unit"]
    if "--level" in args:
        level = args[args.index("--level") + 1]
        words = [word for word in words if levels[word] == level]
    checks = [check(name, "proven" if verb == "run" or os.environ.get("FAKE_PROVEN") == "1" else "unproven")
              for name in words]
print(json.dumps({"checks": checks, "problems": [], "exit": 0, "next": "",
                  "saved": {"runs_made": 1, "runs_answered": 0}}))
''')
        binary.chmod(0o755)
        env = scratch_env(tmp_path)
        env.update(ZONE_CCJIN=str(binary), CODETEAM_MANIFEST=str(manifest), CODETEAM_SESSION="zonetool",
                   CODETEAM_OWNS="zone:bin", CODETEAM_TEST_GROUP=group, CODETEAM_LEDGER_ROOT=str(tmp_path),
                   CODETEAM_ZONE="pkg" if folder else ".", FAKE_PROVEN="1" if proven else "0")
        if landing:
            env["CODETEAM_LANDING"] = "1"

        def tool(*args):
            return run([str(ROOT / "bin/zone-tool"), *args], repo, env)

        return tool, tmp_path / "calls.jsonl"
    return make


class OSProxy:
    """os with uid 501 and every path accessible."""
    def __getattr__(self, name):
        return {"getuid": lambda: 501, "access": lambda *args: True}.get(name) or getattr(os, name)


@pytest.fixture
def launch(patch_zt, monkeypatch):
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    monkeypatch.delenv("CODETEAM_QUEUE_DIR", raising=False)
    state = SimpleNamespace(calls=[], rc=0, stderr="", error=None)

    def run(args, **kwargs):
        state.calls.append((args, kwargs))
        if state.error:
            raise state.error
        return subprocess.CompletedProcess(args, state.rc, "", state.stderr)

    def no_popen(*args, **kwargs):
        raise AssertionError("runner must not be spawned with Popen")

    patch_zt("subprocess", SimpleNamespace(run=run, Popen=no_popen), modules=[zone_tool.start_runner])
    patch_zt("os", OSProxy(), modules=[zone_tool.start_runner])
    return state


@pytest.fixture
def target_check_repo(cli_repo, tmp_path, root):
    """A scratch repo with crate `crates/x`, a stub `cargo` (its directory first on PATH) and a stub native check
    command, each logging its arguments; returns (repo, env, cargo_log, native_log, native)."""
    repo, env, _, git = cli_repo
    (repo / "crates/x").mkdir(parents=True)
    (repo / "crates/x/Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\n')
    git("add", "crates/x/Cargo.toml")
    git("commit", "-qm", "add crate")
    cargo_log = tmp_path / "cargo.log"
    cargo_log.write_text("")
    cargo = tmp_path / "cargo"
    cargo.write_text('#!/bin/sh\npwd >> "$CARGO_CWD"\nprintf "%s\\n" "$@" >> "$CARGO_LOG"\n')
    cargo.chmod(0o755)
    native_log = tmp_path / "native.log"
    native_log.write_text("")
    native = tmp_path / "native"
    native.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> "$NATIVE_LOG"\n')
    native.chmod(0o755)
    env.pop("TARGET", None)
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_TOOL=str(root / "bin/zone-tool"),
               CODETEAM_HOME=str(root), CODETEAM_SLOT_HELD="1", PATH=f"{tmp_path}{os.pathsep}{env['PATH']}",
               CARGO_LOG=str(cargo_log), CARGO_CWD=str(tmp_path / "cargo-cwd"), NATIVE_LOG=str(native_log))
    return repo, env, cargo_log, native_log, native


@pytest.fixture
def sparse_repo(tmp_path, request):
    """A git sparse-checkout repo with build output outside src and a ccwuji manifest."""
    repo = tmp_path / "repo"
    env = scratch_env(tmp_path)
    files = {"src/a.txt": "source\n", "docs/b.txt": "docs\n", "cargo-target/x": "tracked\n"}
    files.update({name: "{}\n" for name in request.param})
    write_tree(repo, files)

    def git(*args):
        return run(["git", *args], repo, env, check=True).stdout.strip()

    for args in (("init", "-q"), ("add", "-f", "."), ("commit", "-qm", "initial"),
                 ("sparse-checkout", "init", "--cone"), ("sparse-checkout", "set", "src")):
        git(*args)
    (repo / "cargo-target/debug").mkdir(parents=True, exist_ok=True)
    (repo / "cargo-target/debug/out").write_text("build output\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')

    def tool(*args, no_manifest=False):
        extra = {} if no_manifest else {"CODETEAM_MANIFEST": str(manifest)}
        return run([str(ROOT / "bin/zone-tool"), *args], repo, {**env, **extra})

    return repo, git, tool


@pytest.fixture
def unresponsive_runner(cli_repo):
    """A scratch queue with a stale runner beat and its runner lock held."""
    _, env, _, _ = cli_repo
    queue = Path(env["CODETEAM_QUEUE_DIR"])
    queue.mkdir()
    env.update(CODETEAM_BUILDQ_STALE="1", CODETEAM_BUILDQ_TICK="0.2", CODETEAM_BUILDQ_START_WAIT="0.5",
               CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", ZONE_CHECK="0")
    (queue.parent / "queue-runner.json").write_text(json.dumps({"beat": time.time() - 100}))
    with (queue / ".runner.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield queue


@pytest.fixture
def held_same_tree_job(cli_repo, root, tmp_path):
    """Submit real same-tree jobs whose test signals a ready FIFO and holds until released; kill any left running."""
    repo, env, _, _ = cli_repo
    ready, release = tmp_path / "ready", tmp_path / "release"
    os.mkfifo(ready)
    os.mkfifo(release)
    command = ["sh", "-c", 'printf "ready\\n" > "$1"; read -r line < "$2"', "sh", str(ready), str(release)]
    base = [str(root / "bin/zone-tool"), "job", "submit", "--class", "dev", "--wait", "30",
            "--key", "cached-wait-fallback"]
    ready_fd = os.open(ready, os.O_RDONLY | os.O_NONBLOCK)
    processes = []

    def submit(*extra):
        processes.append(subprocess.Popen([*base, *extra, "--", *command], cwd=repo, env=env,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
        return processes[-1]

    def wait_ready():
        select.select([ready_fd], [], [])
        assert os.read(ready_fd, 100) == b"ready\n"

    def go():
        with release.open("w") as fifo:
            fifo.write("go\n")

    try:
        yield SimpleNamespace(submit=submit, wait_ready=wait_ready, release=go)
    finally:
        os.close(ready_fd)
        for process in processes:
            if process.poll() is None:
                process.kill()
                process.wait()


@pytest.fixture
def fake_clock_cli(tmp_path):
    """A CLI launcher with an advancing clock, an optional busy-job release and an optional late runner beat."""
    shim = tmp_path / "clock_cli.py"
    shim.write_text('''\
import atexit
import json
import runpy
import sys
import time
from pathlib import Path

tool, beat_path, elapsed_path, busy_path, beat_offset, release_at, beat_at = sys.argv[1:8]
sys.argv = [tool, *sys.argv[8:]]
start = time.time()
now = [start]
busy = Path(busy_path)
beat = Path(beat_path)
if not beat_at:
    beat.write_text(json.dumps({"beat": start - float(beat_offset)}))

def sleep(seconds):
    global beat_at
    now[0] += seconds
    if beat_at and now[0] - start >= float(beat_at):
        beat.write_text(json.dumps({"beat": now[0]}))
        beat_at = ""
    if release_at and now[0] - start >= float(release_at):
        job = json.loads(busy.read_text())
        if job["state"] == "running":
            job["state"] = "done"
            busy.write_text(json.dumps(job))

time.time = lambda: now[0]
time.sleep = sleep
atexit.register(lambda: Path(elapsed_path).write_text(str(now[0] - start)))
runpy.run_path(tool, run_name="__main__")
''')
    return shim


# Queue-scan lock setup: a queue whose scan blocks on a FIFO, so a test can probe the lock mid-scan.
@pytest.fixture
def held_queue(tmp_path):
    """Build a queue with one queued job (plus a running one for an unrivalled claim) and a FIFO job file."""
    def build(operation, rival):
        q = tmp_path / "queue"
        q.mkdir()
        job = {"ticket": "queued", "kind": "run", "class": "dev", "state": "queued", "submitted": 1,
               "key": "slot python", "command": ["true"], "worktree": str(tmp_path),
               "test_flags": ["--salt", "same"], "record": str(tmp_path / "record")}
        (q / "queued.json").write_text(json.dumps(job))
        if operation == "claim_fallback" and not rival:
            running = dict(job, ticket="running", state="running", pid=os.getpid())
            (q / "running.json").write_text(json.dumps(running))
        fifo = q / "zz-hold.json"
        os.mkfifo(fifo)
        return q, job, fifo
    return build


@pytest.fixture
def held_scan():
    """Run a call in a worker thread held on the FIFO; yield a dict that gets "result" once the FIFO is released."""
    @contextmanager
    def scan(fifo, call, *args):
        outcome = {}
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(call, *args)
            while True:
                try:
                    writer = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
                    break
                except OSError as exc:
                    if exc.errno != errno.ENXIO:
                        raise
                    assert not future.done(), "queue scan finished without reading the FIFO"
            try:
                yield outcome
            finally:
                os.write(writer, b"{}")
                os.close(writer)
            outcome["result"] = future.result()
    return scan


@pytest.fixture
def lock_free():
    """Probe the queue's .lock with a non-blocking exclusive flock; True when it could be taken."""
    def probe(q):
        fd = os.open(q / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except BlockingIOError:
                acquired = False
        finally:
            os.close(fd)
        return acquired
    return probe


# Review-findings setup for test_zone_review_findings.py: zone-tool loaded fresh, an isolated git repo, a writer script
# that records reviews from its own process, and a recorder of the temp files the review writer opens.
@pytest.fixture
def module(root):
    """zone-tool loaded fresh from bin/ under the name "zone_tool", once per test."""
    loader = importlib.machinery.SourceFileLoader("zone_tool", str(root / "bin" / "zone-tool"))
    spec = importlib.util.spec_from_loader("zone_tool", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A git repo with one empty commit, with every GIT_ variable cleared and git's config and home kept in tmp_path."""
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    templates = tmp_path / "templates"
    templates.mkdir()
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TEMPLATE_DIR", str(templates))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("HOME", str(tmp_path))
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "--allow-empty", "-m", "initial"],
        check=True, capture_output=True,
    )
    return repo


@pytest.fixture
def writer_script(tmp_path):
    """A script (tool, repo, writer, count) that records count reviews; unless writer is "check" it prints "ready"
    and waits for a line on stdin first, so concurrent writers start together."""
    script = tmp_path / "writer.py"
    script.write_text('''\
import importlib.machinery
import importlib.util
import sys

loader = importlib.machinery.SourceFileLoader("zone_tool_entry", sys.argv[1])
module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(module)
repo, writer, count = sys.argv[2:5]
if writer != "check":
    print("ready", flush=True)
    sys.stdin.readline()
for i in range(int(count)):
    where = f"{writer}-{i}"
    module.record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": [
        {"where": where, "reason": "code-wrong", "text": where}
    ]}, zone="zonetool", wo="agent-abc")
''')
    return script


@pytest.fixture
def opened_tmp_writes(repo, monkeypatch):
    """The .tmp files in repo's .git that os.open opens for writing during the test, in order."""
    opened = []
    real_open = os.open

    def recording_open(path, flags, *args, **kwargs):
        fd = real_open(path, flags, *args, **kwargs)
        path = Path(path)
        if path.parent == repo / ".git" and path.name.endswith(".tmp") and flags & (os.O_WRONLY | os.O_RDWR):
            opened.append(path)
        return fd

    monkeypatch.setattr(os, "open", recording_open)
    return opened


@pytest.fixture
def kind_legs(cli_repo, tmp_path):
    """A scratch package with observable imports, executions and conftest fixtures at both levels."""
    repo, env, tool, _ = cli_repo
    imports, executions = tmp_path / "imports", tmp_path / "executions"
    imports.write_text("")
    executions.write_text("")
    env.update(ZONE_PYTHON=os.sys.executable, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               CODETEAM_KINDS_BY_NAME="1", TEST_IMPORT_LOG=str(imports), TEST_RUN_LOG=str(executions))
    files = {
        "pkg/tests/conftest.py": "import pytest\n@pytest.fixture\ndef outer(): return 'outer'\n",
        "pkg/tests/integration/conftest.py": "import pytest\n@pytest.fixture\ndef inner(): return 'inner'\n",
        "pkg/tests/plain.sh": 'echo shell >> "$TEST_RUN_LOG"\n',
    }
    for kind, name in (("", "n"), ("unit/", "u"), ("integration/", "i"), ("validation/", "v")):
        rel = f"pkg/tests/{kind}test_{name}.py"
        fixture = "outer, inner" if name == "i" else ""
        check = "    assert (outer, inner) == ('outer', 'inner')\n" if name == "i" else ""
        files[rel] = (
            "import json, os\nfrom pathlib import Path\n"
            f"with Path(os.environ['TEST_IMPORT_LOG']).open('a') as log: log.write(json.dumps([{rel!r}, os.environ.get('GROUP')]) + '\\n')\n"
            f"def test_{name}({fixture}):\n"
            f"    with Path(os.environ['TEST_RUN_LOG']).open('a') as log: log.write({name!r} + '\\n')\n"
            + check
        )
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return repo, env, tool, imports, executions


@pytest.fixture
def duration_failure(cli_repo):
    """A failing pytest leg with enough durations to push its assertion out of an unfiltered tail."""
    repo, env, tool, _ = cli_repo
    env.update(ZONE_PYTHON=os.sys.executable, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    (repo / "test_many.py").write_text(
        "import pytest\n@pytest.mark.parametrize('n', range(101))\n"
        "def test_many(n):\n    assert n != 100, 'DISTINCT_FAILURE_TOKEN'\n"
    )
    return repo, tool


@pytest.fixture
def nested_kind_legs(cli_repo, tmp_path, request):
    """Nested integration tests beside unit tests, optionally with an unnamed test."""
    repo, env, tool, _ = cli_repo
    imports, executions = tmp_path / "imports", tmp_path / "executions"
    imports.write_text("")
    executions.write_text("")
    env.update(ZONE_PYTHON=os.sys.executable, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", CODETEAM_KINDS_BY_NAME="1",
               CODETEAM_TEST_GROUP="integration", GROUP="integration", TEST_IMPORT_LOG=str(imports),
               TEST_RUN_LOG=str(executions))
    files = ["pkg/tests/unit/test_u.py", "pkg/tests/unit/integration/test_i2.py"]
    if request.param:
        files.append("pkg/tests/test_n.py")
    for rel in files:
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "import json, os\nfrom pathlib import Path\n"
            f"with Path(os.environ['TEST_IMPORT_LOG']).open('a') as log: log.write(json.dumps([{rel!r}, os.environ.get('GROUP')]) + '\\n')\n"
            f"def test_case():\n    with Path(os.environ['TEST_RUN_LOG']).open('a') as log: log.write({rel!r} + '\\n')\n"
        )
    return repo, tool, imports, executions
