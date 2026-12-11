from types import SimpleNamespace

import pytest

import zone_tool.cmd_test_status as status_module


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
def test_cmd_test_status(tmp_path, monkeypatch, capsys, root, lane, owns, args, missing, expected_rc,
                         expected_words, output_part):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n' + lane)
    binary = tmp_path / "no-ccjin"
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("ZONE_CCJIN", str(binary))
    monkeypatch.delenv("CODETEAM_SESSION", raising=False)
    if owns is None:
        monkeypatch.delenv("CODETEAM_OWNS", raising=False)
    else:
        monkeypatch.setenv("CODETEAM_OWNS", owns)
    monkeypatch.setattr(status_module, "top", lambda: root)
    calls = []

    def fake(argv, **kwargs):
        calls.append(argv)
        if missing:
            raise FileNotFoundError(f"[Errno 2] No such file or directory: '{binary}'")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(status_module, "subprocess", SimpleNamespace(run=fake))
    result = status_module.cmd_test_status(args)
    output = capsys.readouterr()
    assert calls == ([] if expected_words is None else [[str(binary), *expected_words]])
    assert result == expected_rc
    if output_part is not None:
        lines = (output.out + output.err).splitlines()
        assert len(lines) == 1
        assert output_part in lines[0]
        if missing:
            assert str(binary) in lines[0]
