"""Real test-one runs isolate pytest without changing other test commands' TMPDIR."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
TOOL = Path(__file__).resolve().parents[4] / "bin" / "zone-tool"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    caller_tmp = tmp_path / "caller-tmp"
    caller_tmp.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    env = {
        "PATH": os.environ.get("PATH", os.defpath), "HOME": str(home), "TMPDIR": str(caller_tmp),
        "GIT_CEILING_DIRECTORIES": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", "ZONE_CHECK": "0",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "ZONE_PYTHON": sys.executable,
    }
    for args in (["init", "-q"], ["commit", "--allow-empty", "-qm", "initial"]):
        subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True)
    return root, caller_tmp, env


def run(root, env, key, command, salt=""):
    return subprocess.run([str(TOOL), "test", "--key", key, "--salt", salt, "--", *command],
                          cwd=root, env=env, capture_output=True, text=True)


def make_pytest(root, directory, fail=False):
    folder = root / directory
    folder.mkdir()
    (folder / "test_tiny.py").write_text(
        "import json, os\nfrom pathlib import Path\n"
        "def test_tmp_path(tmp_path):\n"
        "    Path(os.environ['TEST_OUT']).write_text(json.dumps(\n"
        "        {'tmpdir': os.environ['TMPDIR'], 'tmp_path': str(tmp_path),\n"
        "         'exists': Path(os.environ['TMPDIR']).is_dir()}))\n"
        f"    assert {not fail}\n"
    )


@pytest.mark.parametrize("fail", [False, True], ids=["pass", "fail"])
def test_direct_test_one_uses_and_removes_own_tmpdir(repo, tmp_path, fail):
    root, caller_tmp, env = repo
    make_pytest(root, "suite", fail=fail)
    output = tmp_path / "observed"
    result = subprocess.run([str(TOOL), "test-one", "suite"], cwd=root,
                            env={**env, "TEST_OUT": str(output)}, capture_output=True, text=True)
    assert result.returncode == int(fail), result.stdout + result.stderr
    observed = json.loads(output.read_text())
    folder = Path(observed["tmpdir"])
    assert observed["exists"] is True
    assert folder != caller_tmp
    assert folder.parent == caller_tmp
    assert Path(observed["tmp_path"]).is_relative_to(folder)
    assert not folder.exists()
    assert caller_tmp.is_dir()


def test_direct_test_one_runs_get_distinct_tmpdirs(repo, tmp_path):
    root, caller_tmp, env = repo
    make_pytest(root, "suite")
    folders = []
    for index in range(2):
        output = tmp_path / f"observed-{index}"
        result = subprocess.run([str(TOOL), "test-one", "suite"], cwd=root,
                                env={**env, "TEST_OUT": str(output)}, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        folders.append(Path(json.loads(output.read_text())["tmpdir"]))
    assert all(folder.parent == caller_tmp for folder in folders)
    assert folders[0] != folders[1]
    assert all(not folder.exists() for folder in folders)


def test_direct_test_one_shell_uses_and_removes_own_tmpdir(repo, tmp_path):
    root, caller_tmp, env = repo
    script = root / "observe.sh"
    script.write_text('printf "%s" "$TMPDIR" > "$TEST_OUT"\n')
    output = tmp_path / "shell-output"
    result = subprocess.run([str(TOOL), "test-one", "observe.sh"], cwd=root,
                            env={**env, "TEST_OUT": str(output)}, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    folder = Path(output.read_text())
    assert folder != caller_tmp
    assert folder.parent == caller_tmp
    assert not folder.exists()


def test_parallel_wrapped_test_one_pytests_use_different_basetemp_roots(repo, tmp_path):
    root, caller_tmp, env = repo
    processes = []
    outputs = [tmp_path / "pytest-one", tmp_path / "pytest-two"]
    for index, output in enumerate(outputs):
        directory = f"suite-{index}"
        make_pytest(root, directory)
        command = [str(TOOL), "test", "--key", f"pytest-{index}", "--",
                   sys.executable, str(TOOL), "test-one", directory]
        processes.append(subprocess.Popen(command, cwd=root, env={**env, "TEST_OUT": str(output)},
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
    results = [process.communicate() for process in processes]
    for process, (stdout, _) in zip(processes, results):
        assert process.returncode == 0, stdout
    observations = [json.loads(output.read_text()) for output in outputs]
    folders = [Path(observed["tmpdir"]) for observed in observations]
    roots = [Path(observed["tmp_path"]).parent.parent for observed in observations]
    assert all(folder.parent == caller_tmp for folder in folders)
    assert all(root.is_relative_to(folder) for root, folder in zip(roots, folders))
    assert roots[0] != roots[1]
    assert all(not folder.exists() for folder in folders)


def test_test_command_preserves_callers_tmpdir(repo, tmp_path):
    root, caller_tmp, env = repo
    output = tmp_path / "command-output"
    result = run(root, {**env, "TEST_OUT": str(output)}, "plain-command",
                 ["sh", "-c", 'printf "%s" "$TMPDIR" > "$TEST_OUT"'])
    assert result.returncode == 0, result.stdout + result.stderr
    assert output.read_text().rstrip("/") == str(caller_tmp).rstrip("/")
    assert caller_tmp.is_dir()


def test_record_preserves_key_salt_and_command(repo):
    root, caller_tmp, env = repo
    result = run(root, env, "fixed-key", ["sh", "-c", "exit 0"], salt="fixed-salt")
    assert result.returncode == 0, result.stdout + result.stderr
    record = json.loads(next(root.glob(".test-record-*.json")).read_text())
    assert record["key"] == "fixed-key"
    assert record["salt"] == "fixed-salt"
    assert record["command"] == "sh -c exit 0"
    assert str(caller_tmp) not in json.dumps(record)
