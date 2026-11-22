"""Real test-one runs isolate their children's TMPDIR without changing other test commands' TMPDIR."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[4] / "bin" / "zone-tool"
OBSERVE_PY = ("import json, os\nfrom pathlib import Path\n"
              "def test_tmp_path(tmp_path):\n"
              "    Path(os.environ['TEST_OUT']).write_text(json.dumps({'tmpdir': os.environ['TMPDIR'],\n"
              "        'tmp_path': str(tmp_path), 'exists': Path(os.environ['TMPDIR']).is_dir()}))\n"
              "    assert {ok}\n")
OBSERVE_SH = ('[ -d "$TMPDIR" ] && exists=true || exists=false\n'
              'printf \'{"tmpdir": "%s", "tmp_path": "%s", "exists": %s}\' "$TMPDIR" "$TMPDIR" "$exists" > "$TEST_OUT"\n')


@pytest.mark.parametrize("target,source,code", [
    pytest.param("suite", OBSERVE_PY.replace("{ok}", "True"), 0, id="pytest-pass"),
    pytest.param("suite", OBSERVE_PY.replace("{ok}", "False"), 1, id="pytest-fail"),
    pytest.param("observe.sh", OBSERVE_SH, 0, id="shell"),
])
def test_each_test_one_run_uses_and_removes_its_own_tmpdir(cli_repo, caller_tmp, tmp_path, target, source, code):
    repo, env, tool, _ = cli_repo
    (repo / "suite").mkdir()
    (repo / ("suite/test_tiny.py" if target == "suite" else target)).write_text(source)
    folders = []
    for index in range(2):
        env["TEST_OUT"] = str(tmp_path / f"observed-{index}")
        result = tool("test-one", target)
        assert result.returncode == code, result.stdout + result.stderr
        observed = json.loads(Path(env["TEST_OUT"]).read_text())
        folders.append(Path(observed["tmpdir"]))
        assert observed["exists"] is True
        assert Path(observed["tmp_path"]).is_relative_to(folders[-1])
    assert all(folder.parent == caller_tmp and not folder.exists() for folder in folders)
    assert folders[0] != folders[1]
    assert caller_tmp.is_dir()


def test_parallel_wrapped_test_one_pytests_use_different_basetemp_roots(cli_repo, caller_tmp, tmp_path):
    repo, env, _, _ = cli_repo
    processes, outputs = [], [tmp_path / "pytest-one", tmp_path / "pytest-two"]
    for index, output in enumerate(outputs):
        (repo / f"suite-{index}").mkdir()
        (repo / f"suite-{index}/test_tiny.py").write_text(OBSERVE_PY.replace("{ok}", "True"))
        command = [str(TOOL), "test", "--key", f"pytest-{index}", "--", sys.executable, str(TOOL), "test-one",
                   f"suite-{index}"]
        processes.append(subprocess.Popen(command, cwd=repo, env={**env, "TEST_OUT": str(output)},
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
    for process in processes:
        stdout, _ = process.communicate(timeout=300)
        assert process.returncode == 0, stdout
    observations = [json.loads(output.read_text()) for output in outputs]
    folders = [Path(observed["tmpdir"]) for observed in observations]
    roots = [Path(observed["tmp_path"]).parent.parent for observed in observations]
    assert all(folder.parent == caller_tmp and not folder.exists() for folder in folders)
    assert all(root.is_relative_to(folder) for root, folder in zip(roots, folders))
    assert roots[0] != roots[1]


def test_test_command_keeps_callers_tmpdir_and_records_key_salt_and_command(cli_repo, caller_tmp, tmp_path):
    repo, env, tool, _ = cli_repo
    env["TEST_OUT"] = str(tmp_path / "command-output")
    result = tool("test", "--key", "fixed-key", "--salt", "fixed-salt", "--",
                  "sh", "-c", 'printf %s "$TMPDIR" > "$TEST_OUT"')
    assert result.returncode == 0, result.stdout + result.stderr
    assert Path(env["TEST_OUT"]).read_text().rstrip("/") == str(caller_tmp)
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
    assert (record["key"], record["salt"]) == ("fixed-key", "fixed-salt")
    assert record["command"] == 'sh -c printf %s "$TMPDIR" > "$TEST_OUT"'
    assert str(caller_tmp) not in json.dumps(record)
