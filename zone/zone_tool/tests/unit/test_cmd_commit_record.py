import pytest

import zone_tool.cmd_commit_record as commit_module


@pytest.mark.parametrize("name,expected_rc,expected_calls", [
    pytest.param("", 2, [], id="nameless-lane"),
    pytest.param('name = "lane"\n', 0, [["proven", "abc"]], id="named-lane-filters-checks"),
])
def test_cmd_commit_record(tmp_path, monkeypatch, name, expected_rc, expected_calls):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n[[lanes]]\n' + name
                        + 'owns = ["x", "y"]\njin_checks = { unit = ["u"] }\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("CODETEAM_OWNS", "x:y")
    monkeypatch.delenv("CODETEAM_SESSION", raising=False)
    monkeypatch.setattr(commit_module, "top", lambda: tmp_path)
    monkeypatch.setattr(commit_module, "git", lambda *args, **kwargs: "abc\n")
    calls = []

    def ccjin(root, words):
        calls.append(words)
        return {"checks": [
            {"id": "u", "verdict": "proven", "receipt": "r", "level": "unit"},
            {"id": "other", "verdict": "failed", "receipt": "r2", "level": "unit"},
        ]}

    monkeypatch.setattr(commit_module, "ccjin_json", ccjin)
    result = commit_module.cmd_commit_record(["HEAD"])
    assert calls == expected_calls
    assert result == expected_rc
