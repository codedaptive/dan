import subprocess

import zone_tool.stale_folder as stale_folder_module


def test_stale_folder_jj_calls_have_no_timeout(tmp_path, monkeypatch):
    (tmp_path / ".jj").mkdir()
    config = tmp_path / "jj-config.toml"
    config.write_text("")
    calls = []

    def run(args, **kwargs):
        calls.append(kwargs)
        stdout = 'Current operation: OperationId("ab12")' if "debug" in args else "1234567890abcdef"
        return subprocess.CompletedProcess(args, 0, stdout=stdout, stderr="")

    monkeypatch.setattr(stale_folder_module.subprocess, "run", run)
    assert stale_folder_module.stale_folder(tmp_path, {"JJ_CONFIG": str(config)}) is None
    assert len(calls) == 3
    assert all("timeout" not in call for call in calls), calls
