
import dan.zone.cmd_test_status as status_module
import pytest


@pytest.mark.parametrize("lane,owns,args,missing,expected_rc,expected_words,output_part", [
    pytest.param("", None, ["some-check"], True, 2, ["status", "some-check"], "ccjin could not start: ",
                 id="missing-binary"),
    pytest.param('[[lanes]]\nowns = ["x", "y"]\njin_checks = { unit = ["u"] }\n',
                 "x:y", [], False, 2, None, "x:y", id="nameless-lane"),
    pytest.param("", None, [], False, 0, ["status"], None, id="no-lane"),
    pytest.param('[[lanes]]\nname = "z"\nowns = ["x", "y"]\n'
                 'jin_checks = { unit = ["u1"], zone = ["z1"] }\n',
                 "x:y", [], False, 0, ["status", "u1", "z1"], None, id="named-lane"),
])
def test_cmd_test_status(zone_ports, tmp_path, monkeypatch, capsys, root, lane, owns, args, missing, expected_rc,
                         expected_words, output_part):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\nroot_files = ["jin.toml"]\n' + lane)
    binary = tmp_path / "no-ccjin"
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    zone_ports.env["ZONE_CCJIN"] = str(binary)
    zone_ports.env.pop("CODETEAM_SESSION", None)
    if owns is None:
        zone_ports.env.pop("CODETEAM_OWNS", None)
    else:
        zone_ports.env["CODETEAM_OWNS"] = owns

    calls = []

    def fake(folder, words, **kwargs):
        from dan.model.errors import ProcessError
        argv = [kwargs["env"]["ZONE_CCJIN"], *words]
        calls.append(argv)
        if missing:
            raise ProcessError(f"[Errno 2] No such file or directory: '{binary}'")
        return 0

    monkeypatch.setattr(zone_ports.jin, "display", fake)
    result = status_module.cmd_test_status(args, ports=zone_ports)
    output = capsys.readouterr()
    assert calls == ([] if expected_words is None else [[str(binary), *expected_words]])
    assert result == expected_rc
    if output_part is not None:
        lines = (output.out + output.err).splitlines()
        assert len(lines) == 1
        assert output_part in lines[0]
        if missing:
            assert str(binary) in lines[0]
