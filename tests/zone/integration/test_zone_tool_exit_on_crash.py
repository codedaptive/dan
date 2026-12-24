# codechi:test zit
import pytest
from dan.paths.env_name import env_name
from dan.zone.exit_on_crash import exit_on_crash


@pytest.mark.parametrize("ccjin,error,code,stderr", [
    pytest.param(True, None, 17, None, id="ccjin-return"),
    pytest.param(False, None, 17, None, id="other-return"),
    pytest.param(True, ValueError("test crash"), 2, "ValueError: test crash", id="ccjin-exception"),
    pytest.param(False, ValueError("test crash"), ValueError, None, id="other-exception"),
    pytest.param(True, SystemExit("usage: zone-tool test"), 2, "usage: zone-tool test\n", id="ccjin-exit-message"),
    pytest.param(True, SystemExit(1), 2, None, id="ccjin-exit-one"),
    pytest.param(True, SystemExit(5), 5, None, id="ccjin-exit-five-propagates"),
])
def test_exit_on_crash(zone_ports, tmp_path, capsys, ccjin, error, code, stderr):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    environ = {env_name("CODETEAM_MANIFEST"): str(manifest)} if ccjin else {}

    def command(args):
        assert args == ["arg"]
        if error is not None:
            raise error
        return 17

    if code is ValueError:
        with pytest.raises(ValueError) as caught:
            exit_on_crash(command, ["arg"], environ, ports=zone_ports)
        assert caught.value is error
    elif isinstance(error, SystemExit) and code == 5:
        with pytest.raises(SystemExit) as caught:
            exit_on_crash(command, ["arg"], environ, ports=zone_ports)
        assert caught.value.code == 5
    else:
        assert exit_on_crash(command, ["arg"], environ, ports=zone_ports) == code
        if stderr:
            assert stderr in capsys.readouterr().err
