"""Test API-error stalls and git's PATH."""
import os
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("later_user, expected", [(False, "rate_limit"), (True, None)], ids=["error", "cleared"])
def test_api_error_stall(runtime_codeteam, tmp_path, later_user, expected):
    transcript = tmp_path / "apierr.jsonl"
    transcript.write_text(
        '{"type":"user","message":{"content":"go"},"timestamp":"2026-10-24T13:20:00Z"}\n'
        '{"type":"assistant","isApiErrorMessage":true,"error":"rate_limit","timestamp":"2026-10-24T13:24:12Z","message":{"model":"<synthetic>"}}\n'
        '{"type":"system","subtype":"turn_duration","timestamp":"2026-10-24T13:24:13Z"}\n'
        + ('{"type":"user","message":{"content":"resume"},"timestamp":"2026-10-24T13:40:00Z"}\n' if later_user else "")
    )
    result = runtime_codeteam.api_error_stall(transcript)
    assert result == (None if later_user else (expected, 1792848252.0))


@pytest.mark.parametrize("stamp,expected", [("1970-01-01T00:00:00Z", 0), ("invalid", 42)])
def test_api_error_timestamp(runtime_codeteam, tmp_path, monkeypatch, stamp, expected):
    transcript = tmp_path / "stall.jsonl"
    transcript.write_text('{"type":"assistant","isApiErrorMessage":true,"timestamp":"' + stamp + '"}\n')
    monkeypatch.setattr(runtime_codeteam, "time", SimpleNamespace(time=lambda: 42))
    assert runtime_codeteam.api_error_stall(transcript) == ("api error", expected)
    assert runtime_codeteam.api_error_stall(transcript, tail_bytes=4) is None


@pytest.mark.parametrize("path, expected", [
    ("/usr/bin:/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"),
    ("/usr/bin:/opt/homebrew/bin:/bin", "/usr/bin:/opt/homebrew/bin:/usr/local/bin:/bin"),
    ("/usr/local/bin:/usr/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/bin"),
    ("/opt/homebrew/bin:/usr/local/bin:/usr/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/bin"),
    ("/usr/local/bin:/opt/homebrew/bin:/usr/bin", "/usr/local/bin:/opt/homebrew/bin:/usr/bin"),
    ("/usr/bin:/bin", None),
], ids=["neither", "homebrew-present", "local-present", "homebrew-first", "local-first", "real-disk"])
def test_git_env_path(runtime_codeteam, monkeypatch, path, expected):
    monkeypatch.setenv("PATH", path)
    if expected is not None:
        monkeypatch.setattr(runtime_codeteam, "Path", lambda _: SimpleNamespace(is_dir=lambda: True))
        assert runtime_codeteam._git_env()["PATH"] == expected
    else:
        prefix = "/opt/homebrew/bin:/usr/local/bin:" if os.path.isdir("/usr/local/bin") else "/opt/homebrew/bin:"
        assert runtime_codeteam._git_env()["PATH"].startswith(prefix)
