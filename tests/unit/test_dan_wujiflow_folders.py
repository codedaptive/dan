# codechi:test zut
import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.wujiflow import fake_workflow
from dan.wujiflow.api import Workflow


@pytest.mark.parametrize("failed", [
    pytest.param(False, id="zone-clean-passes"),
    pytest.param(True, id="zone-clean-fails"),
])
def test_add_request_folder(tmp_path, monkeypatch, failed):
    flow = fake_workflow(Workflow, tmp_path)
    flow.env = {"PATH": "/bin", "MAKEFILES": "/x.mk", "CODETEAM_HOME": "/elsewhere"}
    flow.proc = FakeProc(FakeClock(), cwd=str(tmp_path))
    flow.wuji.initialize(tmp_path, "main", "integration", {"a": ["src"]})
    folder = tmp_path / "folder"
    paths = [f"{i:04d}-" + "x" * 55 for i in range(1077)]
    answer = {"verb": "need", "ok": False, "outcome": "failed", "lines": ["git could not be run"]}
    need_error = JjError("need error")
    need_error.answer = answer
    events, needs = [], []
    remove = flow.wuji.remove

    def need(folder, path, *, wait=True):
        needs.append((folder, path, wait))
        raise need_error

    def make(call):
        events.append((call.argv, call.cwd, call.env))
        return 0, Result(int(failed), b"", b"clean failed")

    def record_remove(repo, folder, *, drop=False, wait=True):
        events.append((("remove", repo, folder, drop, wait), None, None))
        return remove(repo, folder, drop=drop, wait=wait)

    monkeypatch.setattr(flow.wuji, "need", need)
    monkeypatch.setattr(flow.wuji, "remove", record_remove)
    flow.proc.programs["make"] = make
    with pytest.raises(JjError) as caught:
        flow.add_request_folder(tmp_path, tmp_path / "zone", folder, "name", "zone/a", paths, wait=False)

    expected = [(("make", "-C", str(folder), "-f", "/home/devlop/codeteam/zone/zone.mk", "zone-clean"),
                 str(folder), {"PATH": "/bin"})]
    if not failed:
        expected.append((("remove", tmp_path, folder, True, False), None, None))
    assert events == expected
    assert needs == [(folder, paths[1074], False)] * 2
    assert (folder in flow.wuji.folders) is failed
    assert str(caught.value).startswith(
        f"ccwuji need {paths[1074]} failed twice because git could not be run: need error"
    )
    assert caught.value.answer == answer
    if failed:
        assert "make zone-clean" in str(caught.value)
        assert f"the folder is still at {folder}" in str(caught.value)
    else:
        assert f"the folder {folder} was removed" in str(caught.value)
