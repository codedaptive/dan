
import dan.zone.ccjin_json as ccjin_json_module
import pytest


@pytest.mark.parametrize("words,verb", [
    (["status", "x"], "status"),
    (["run", "pkg-test"], "run"),
])
def test_ccjin_json_missing_binary(zone_ports, tmp_path, monkeypatch, capsys, words, verb):
    missing = tmp_path / "no-ccjin"
    zone_ports.env["ZONE_CCJIN"] = str(missing)

    def fake(*args, **kwargs):
        from dan.model.errors import ProcessError
        raise ProcessError(f"[Errno 2] No such file or directory: '{missing}'")

    monkeypatch.setattr(zone_ports.jin, "answer", fake)
    try:
        answer = ccjin_json_module.ccjin_json(tmp_path, words, ports=zone_ports)
    except OSError as error:
        assert False, f"ccjin_json raised instead of returning an error: {error}"
    reason = answer.pop("reason")
    assert answer == {"verb": verb, "error": "broken", "exit": 2, "next": ""}
    assert reason.startswith("ccjin could not start: ")
    assert str(missing) in reason
    assert capsys.readouterr().err.splitlines() == [reason]
