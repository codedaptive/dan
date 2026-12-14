"""Setup for zone-tool's integration tests.

Past 150 lines: this is the folder's one shared setup file (small-files rule 4), so every fixture here lives together.
"""
import fcntl
import json
import os
import select
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from zone.conftest import ROOT, run, scratch_env, write_tree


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
def module(root):
    """Operations bound after the case has set its checkout, cwd and environment."""
    from dan.program.zone import zone_ports
    from dan.zone.cmd_check import cmd_check
    from dan.zone.cmd_grant import cmd_grant
    from dan.zone.cmd_job_submit import cmd_job_submit
    from dan.zone.record_review import record_review
    from dan.zone.review_findings import review_findings

    def bind(operation):
        return lambda *args, **kw: operation(*args, **kw, ports=zone_ports())

    return SimpleNamespace(__file__=str(root / "bin/zone-tool"), record_review=bind(record_review),
                           review_findings=bind(review_findings), cmd_check=bind(cmd_check),
                           cmd_grant=bind(cmd_grant), cmd_job_submit=bind(cmd_job_submit))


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
import sys

from pathlib import Path
root = Path(sys.argv[1]).parents[1]
sys.path[:0] = [str(root / "lib"), str(root / "share")]
from dan.program.zone import zone_ports
from dan.zone.record_review import record_review
ports = zone_ports()
repo, writer, count = sys.argv[2:5]
if writer != "check":
    print("ready", flush=True)
    sys.stdin.readline()
for i in range(int(count)):
    where = f"{writer}-{i}"
    record_review(repo, {"unit": "u", "review": "counted", "verdict": "FAIL", "findings": [
        {"where": where, "reason": "code-wrong", "text": where}
    ]}, zone="zonetool", wo="agent-abc", ports=ports)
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
