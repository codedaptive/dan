"""Unit contracts for the best-effort folder index seed."""
import importlib
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_seed_folder_unit")


@pytest.mark.parametrize(
    "enabled,indexes,script,ting,wait,fail,commands,waited",
    [
        pytest.param(False, set(), True, True, True, None, [], [], id="disabled"),
        pytest.param(True, set(), True, True, True, None, ["graph", "ting"], ["graph", "ting"], id="both-wait"),
        pytest.param(True, set(), True, True, False, None, ["graph", "ting"], [], id="both-background"),
        pytest.param(True, {"codegraph.db"}, True, True, True, None, ["ting"], ["ting"], id="graph-present"),
        pytest.param(True, {"tessera.db"}, True, True, True, None, ["graph"], ["graph"], id="ting-present"),
        pytest.param(True, set(), False, True, True, None, ["ting"], ["ting"], id="script-missing"),
        pytest.param(True, set(), True, False, True, None, ["graph"], ["graph"], id="ting-unavailable"),
        pytest.param(True, {"codegraph.db", "tessera.db"}, True, True, True, None, [], [], id="both-present"),
        pytest.param(True, set(), True, True, True, "graph", ["graph", "ting"], ["ting"], id="graph-start-error"),
        pytest.param(True, set(), True, True, True, "ting", ["graph", "ting"], ["graph"], id="ting-start-error"),
    ],
)
def test_seed_folder(monkeypatch, enabled, indexes, script, ting, wait, fail, commands, waited):
    folder = Path("/test/folder")
    monkeypatch.setattr(Path, "exists", lambda path: script if path.name == "codeteam-seed-index" else path.name in indexes)
    monkeypatch.setattr(cl, "HERE", Path("/test/bin"))
    monkeypatch.setattr(cl, "CCTING", "ting", raising=False)
    monkeypatch.setattr(cl, "shutil", SimpleNamespace(which=lambda name: "/bin/ting" if ting and name == "ting" else None))
    processes = {name: Mock() for name in ("graph", "ting")}

    def spawn(argv, **kwargs):
        name = "ting" if argv[0] == "ting" else "graph"
        if name == fail:
            raise OSError("cannot spawn")
        return processes[name]

    popen = Mock(side_effect=spawn)
    monkeypatch.setattr(cl, "subprocess", SimpleNamespace(Popen=popen, DEVNULL=subprocess.DEVNULL))
    team = SimpleNamespace(c=lambda key, default: enabled if key == "seed_index" else default)
    expected = {
        "graph": call(["/test/bin/codeteam-seed-index", "/test/folder"], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True),
        "ting": call(["ting", "init", "/test/folder"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True),
    }

    assert cl.seed_folder(team, folder, wait=wait) is None
    assert popen.call_count == len(commands)
    popen.assert_has_calls([expected[name] for name in commands], any_order=True)
    for name, process in processes.items():
        assert process.wait.call_count == (1 if name in waited else 0)
