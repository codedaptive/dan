import dan.zone.cmd_commit_record as commit_module
import pytest


@pytest.mark.parametrize("name,clean,verdict,caller_env,exit_code,expected_rc,expected_calls,output", [
    pytest.param("", False, "proven", [], 0, 2, [], "", id="nameless-lane"),
    pytest.param('name = "lane"\n', False, "proven", [], 0, 0, [["proven", "abc"]], "proven",
                 id="named-lane-filters-checks"),
    pytest.param('name = "lane"\n', True, "unproven", ["MOOT_X"], 6, 2, [["status", "u"]], "MOOT_X",
                 id="status-caller-env-differs"),
    pytest.param('name = "lane"\n', True, "proven", [], 0, 0, [["status", "u"]], "proven", id="status-proven"),
    pytest.param('name = "lane"\n', True, "failed", [], 1, 1, [["status", "u"]], "failed", id="status-failed"),
    pytest.param('name = "lane"\n', True, "unproven", [], 6, 2, [["status", "u"]], "none:", id="status-none"),
])
def test_cmd_commit_record(zone_ports, tmp_path, monkeypatch, capsys, name, clean, verdict, caller_env, exit_code,
                           expected_rc, expected_calls, output):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[land]\nroot_files = ["jin.toml"]\n[[lanes]]\n' + name
                        + 'owns = ["x", "y"]\njin_checks = { unit = ["u"] }\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    zone_ports.env["CODETEAM_OWNS"] = "x:y"
    zone_ports.env.pop("CODETEAM_SESSION", None)

    monkeypatch.setattr(zone_ports.git, "resolve", lambda *args: "abc")
    monkeypatch.setattr(zone_ports.git, "status", lambda *args, **kwargs: {} if clean else {"file": " M"})
    calls = []

    def ccjin(root, words, **kwargs):
        calls.append(words)
        return {"exit": exit_code, "checks": [
            {"id": "u", "verdict": verdict, "caller_env": caller_env, "receipt": "r", "level": "unit"},
            {"id": "other", "verdict": "failed", "receipt": "r2", "level": "unit"},
        ]}

    monkeypatch.setattr(commit_module, "ccjin_json", ccjin)
    result = commit_module.cmd_commit_record(["HEAD"], ports=zone_ports)
    assert calls == expected_calls
    assert result == expected_rc
    assert output in capsys.readouterr().out
