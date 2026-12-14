"""Composition of the loop's paths and its path-loaded queue."""
from pathlib import Path

import pytest
from codeteam2.program import model_turns_path


@pytest.mark.parametrize("name", ["first.json", "second.json"])
def test_model_turns_path(tmp_path, monkeypatch, name):
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "before.json"))
    assert model_turns_path() == tmp_path / "before.json"
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / name))
    assert model_turns_path() == tmp_path / name
    monkeypatch.delenv("CODETEAM_MODEL_TURNS")
    assert model_turns_path() == Path.home() / ".local/state/codeteam2/model-turns.json"


@pytest.mark.parametrize("present", [pytest.param(True, id="loads"), pytest.param(False, id="missing-file")])
def test_load_docs_queue(tmp_path, monkeypatch, present):
    from codeteam2 import docs_loader as loader
    monkeypatch.setattr(loader, "CT_HOME", tmp_path)
    if present:
        (tmp_path / "bin" / "land_v55").mkdir(parents=True)
        (tmp_path / "bin" / "land_v55" / "docs_queue.py").write_text("def docs_next(root):\n    return 'stub'\n")
        assert loader.load_docs_queue().docs_next(tmp_path) == "stub"
    else:
        with pytest.raises(FileNotFoundError):
            loader.load_docs_queue()


def test_disk_probe_uses_runtime_process_port(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from codeteam2 import program
    from dan.model.process import Result
    from dan.testing import scheduler as loop

    monkeypatch.setattr(program, "proc", loop.machine.proc)
    logs = []
    team = SimpleNamespace(data=SimpleNamespace(root=tmp_path), herdr_session="private")
    rt = program.open_runtime(team, log=logs.append, store=loop.FakeStore())
    state = {}
    # No osascript in this process table. A failed launch is an unreadable volume.
    rt.disk_watch(state, 1000)
    assert logs == ["disk check skipped: free space unreadable"]
    assert state == {"_disk": {"at": 1000}}

    def capacity(request):
        assert request.argv[:4] == ("osascript", "-l", "JavaScript", "-e")
        assert request.argv[-1] == str(tmp_path)
        return 0, Result(0, b"107374182400\n")

    rt.ports.proc.programs["osascript"] = capacity
    rt.disk_watch(state, 1060)
    assert state["_disk"]["free_gib"] == 100.0
    assert len(rt.ports.proc.processes) == 1
