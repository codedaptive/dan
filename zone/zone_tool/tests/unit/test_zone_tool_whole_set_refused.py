import pytest

from zone_tool.whole_set_refused import whole_set_refused


@pytest.mark.parametrize("request_folder,landing,group,target,expected", [
    pytest.param(True, False, "integration", ".", True, id="refused"),
    pytest.param(True, False, "validation", ".", True, id="validation-root"),
    pytest.param(True, True, "integration", ".", False, id="landing"),
    pytest.param(False, False, "integration", ".", False, id="outside-request"),
    pytest.param(True, False, "unit", ".", False, id="unit"),
    pytest.param(True, False, "unit", "pkg", False, id="unit-folder"),
    pytest.param(True, False, "integration", "pkg", True, id="sub-folder"),
    pytest.param(True, False, "integration", "pkg/test_x.py", False, id="file-target"),
    pytest.param(True, False, "integration", "~/wo/team", True, id="home-root"),
    pytest.param(True, False, "integration", "~/wo/team/pkg", True, id="home-folder"),
])
def test_whole_set_refused(tmp_path, monkeypatch, capsys, request_folder, landing, group, target, expected):
    root = tmp_path / ("wo" if request_folder else "lane") / "team"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "test_x.py").touch()
    monkeypatch.delenv("CODETEAM_LANDING", raising=False)
    monkeypatch.delenv("GROUP", raising=False)
    monkeypatch.setenv("CODETEAM_TEST_GROUP", group)
    monkeypatch.setenv("HOME", str(tmp_path))
    if landing:
        monkeypatch.setenv("CODETEAM_LANDING", "1")

    assert whole_set_refused(root, target) is expected
    stderr = capsys.readouterr().err
    if expected:
        assert stderr.startswith("REFUSED:") and len(stderr.splitlines()) == 1
    else:
        assert stderr == ""
