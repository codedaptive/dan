# codechi:test zut
from dan.zone import configured_manifest as module

import pytest


@pytest.mark.parametrize("filename,contents,expected,error", [
    pytest.param("missing.toml", None, None, "No such file or directory", id="missing-file"),
    pytest.param("bad.toml", "= =", None, "Invalid statement", id="bad-toml"),
    pytest.param(None, None, None, None, id="unset"),
    pytest.param("", None, None, None, id="empty"),
    pytest.param("good.toml", 'name = "team"', {"name": "team"}, None, id="good"),
])
def test_team_manifest(monkeypatch, zone_ports, tmp_path, capsys, filename, contents, expected, error):
    monkeypatch.setattr(module, "_reported", False)
    path = tmp_path / filename if filename else None
    if contents is not None:
        zone_ports.files.write_atomic(path, contents)
    environ = {} if filename is None else {"CODETEAM_MANIFEST": str(path) if path else ""}

    assert module.configured_manifest(environ, ports=zone_ports) == expected
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == (1 if error else 0)
    if error:
        assert str(path) in lines[0]
        assert error in lines[0]
        environ = {"CODETEAM_MANIFEST": str(tmp_path / "other-missing.toml")}
    assert module.configured_manifest(environ, ports=zone_ports) == expected
    assert capsys.readouterr().err == ""
