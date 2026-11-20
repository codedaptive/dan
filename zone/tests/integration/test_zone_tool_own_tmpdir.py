"""Real zone-tool runs isolate and remove their subprocess temporary directories."""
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
TOOL = Path(__file__).resolve().parents[3] / "bin" / "zone-tool"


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
    }
    for args in (["init", "-q"], ["commit", "--allow-empty", "-qm", "initial"]):
        subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True)
    return root, caller_tmp, env


def run(root, env, key, command, salt=""):
    return subprocess.run([str(TOOL), "test", "--key", key, "--salt", salt, "--", *command],
                          cwd=root, env=env, capture_output=True, text=True)


def observe_command(output, exit_code):
    return [sys.executable, "-c", "import os,pathlib,sys; "
            f"pathlib.Path({str(output)!r}).write_text(os.environ['TMPDIR'] + '\\n' + "
            "str(pathlib.Path(os.environ['TMPDIR']).is_dir())); "
            f"sys.exit({exit_code})"]


def test_each_run_receives_a_distinct_direct_child_of_caller_tmpdir(repo, tmp_path):
    root, caller_tmp, env = repo
    seen = []
    for index in range(2):
        output = tmp_path / f"observed-{index}"
        result = run(root, env, f"child-{index}", observe_command(output, 0))
        assert result.returncode == 0, result.stdout + result.stderr
        folder, existed = output.read_text().splitlines()
        assert existed == "True"
        seen.append(Path(folder))
    assert all(folder.parent == caller_tmp and folder != caller_tmp for folder in seen)
    assert seen[0] != seen[1]


@pytest.mark.parametrize("exit_code", [0, 7], ids=["pass", "fail"])
def test_run_directory_exists_during_command_and_is_removed_on_exit(repo, tmp_path, exit_code):
    root, caller_tmp, env = repo
    output = tmp_path / "observed"
    result = run(root, env, "cleanup", observe_command(output, exit_code))
    assert result.returncode == exit_code, result.stdout + result.stderr
    folder, existed = output.read_text().splitlines()
    assert existed == "True"
    assert not Path(folder).exists()
    assert caller_tmp.is_dir()


def test_parallel_pytest_runs_use_different_temporary_roots(repo, tmp_path):
    root, caller_tmp, env = repo
    (root / "test_tiny.py").write_text(
        "import os\nfrom pathlib import Path\n"
        "def test_tmp_path(tmp_path):\n"
        "    (tmp_path / 'data').write_text('ok')\n"
        "    Path(os.environ['TEST_OUT']).write_text(str(tmp_path))\n"
    )
    processes = []
    outputs = [tmp_path / "pytest-one", tmp_path / "pytest-two"]
    for index, output in enumerate(outputs):
        command = [str(TOOL), "test", "--key", f"pytest-{index}", "--",
                   sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_tiny.py"]
        processes.append(subprocess.Popen(command, cwd=root, env={**env, "TEST_OUT": str(output)},
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
    results = [process.communicate() for process in processes]
    for process, (stdout, _) in zip(processes, results):
        assert process.returncode == 0, stdout
    roots = [Path(output.read_text()).relative_to(caller_tmp).parts[0] for output in outputs]
    assert roots[0] != roots[1]


def test_record_preserves_key_salt_and_command(repo):
    root, caller_tmp, env = repo
    result = run(root, env, "fixed-key", ["sh", "-c", "exit 0"], salt="fixed-salt")
    assert result.returncode == 0, result.stdout + result.stderr
    record = json.loads(next(root.glob(".test-record-*.json")).read_text())
    assert record["key"] == "fixed-key"
    assert record["salt"] == "fixed-salt"
    assert record["command"] == "sh -c exit 0"
    assert str(caller_tmp) not in json.dumps(record)
