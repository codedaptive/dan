# codechi:test zit
"""Test API-error stalls and git's PATH."""
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.api_resume.resume import api_error_stall
from dan.runtime.git import _git_env
from dan.team.read_tail import read_tail


@pytest.fixture
def transcript_ports(tmp_path):
    clock = FakeClock(42)
    files = FakeFiles(tmp_path, clock=clock)
    return SimpleNamespace(clock=clock, files=files, read_tail=partial(read_tail, files))


@pytest.mark.parametrize("later_user, expected", [(False, "rate_limit"), (True, None)], ids=["error", "cleared"])
def test_api_error_stall(transcript_ports, tmp_path, later_user, expected):
    transcript = tmp_path / "apierr.jsonl"
    transcript_ports.files.write_text(transcript,
        '{"type":"user","message":{"content":"go"},"timestamp":"2026-10-24T13:20:00Z"}\n'
        '{"type":"assistant","isApiErrorMessage":true,"error":"rate_limit","timestamp":"2026-10-24T13:24:12Z","message":{"model":"<synthetic>"}}\n'
        '{"type":"system","subtype":"turn_duration","timestamp":"2026-10-24T13:24:13Z"}\n'
        + ('{"type":"user","message":{"content":"resume"},"timestamp":"2026-10-24T13:40:00Z"}\n' if later_user else "")
    )
    result = api_error_stall(transcript_ports, transcript)
    assert result == (None if later_user else (expected, 1792848252.0))


@pytest.mark.parametrize("stamp,expected", [("1970-01-01T00:00:00Z", 0), ("invalid", 42)])
def test_api_error_timestamp(transcript_ports, tmp_path, stamp, expected):
    transcript = tmp_path / "stall.jsonl"
    transcript_ports.files.write_text(transcript, '{"type":"assistant","isApiErrorMessage":true,"timestamp":"' + stamp + '"}\n')
    assert api_error_stall(transcript_ports, transcript) == ("api error", expected)
    assert api_error_stall(transcript_ports, transcript, tail_bytes=4) is None


@pytest.mark.parametrize("path, expected", [
    ("/usr/bin:/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"),
    ("/usr/bin:/opt/homebrew/bin:/bin", "/usr/bin:/opt/homebrew/bin:/usr/local/bin:/bin"),
    ("/usr/local/bin:/usr/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/bin"),
    ("/opt/homebrew/bin:/usr/local/bin:/usr/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/bin"),
    ("/usr/local/bin:/opt/homebrew/bin:/usr/bin", "/usr/local/bin:/opt/homebrew/bin:/usr/bin"),
    ("/usr/bin:/bin", "/usr/bin:/bin"),
], ids=["neither", "homebrew-present", "local-present", "homebrew-first", "local-first", "no-homebrew"])
def test_git_env_path(path, expected):
    folders = () if path == expected == "/usr/bin:/bin" else (Path("/opt/homebrew/bin"), Path("/usr/local/bin"))
    files = FakeFiles(*folders, clock=FakeClock())
    assert _git_env(SimpleNamespace(files=files, env={"PATH": path}))["PATH"] == expected
