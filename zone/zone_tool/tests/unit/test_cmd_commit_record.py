import pytest

import zone_tool.cmd_commit_record as commit_module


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
def test_cmd_commit_record(tmp_path, monkeypatch, capsys, name, clean, verdict, caller_env, exit_code,
                           expected_rc, expected_calls, output):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n[[lanes]]\n' + name
                        + 'owns = ["x", "y"]\njin_checks = { unit = ["u"] }\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("CODETEAM_OWNS", "x:y")
    monkeypatch.delenv("CODETEAM_SESSION", raising=False)
    monkeypatch.setattr(commit_module, "top", lambda: tmp_path)
    monkeypatch.setattr(commit_module, "git", lambda *args, **kwargs: "" if clean and args == ("status", "--porcelain") else "abc\n")
    calls = []

    def ccjin(root, words):
        calls.append(words)
        return {"exit": exit_code, "checks": [
            {"id": "u", "verdict": verdict, "caller_env": caller_env, "receipt": "r", "level": "unit"},
            {"id": "other", "verdict": "failed", "receipt": "r2", "level": "unit"},
        ]}

    monkeypatch.setattr(commit_module, "ccjin_json", ccjin)
    result = commit_module.cmd_commit_record(["HEAD"])
    assert calls == expected_calls
    assert result == expected_rc
    assert output in capsys.readouterr().out
