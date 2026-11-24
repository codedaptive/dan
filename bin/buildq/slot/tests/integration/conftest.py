import pytest


@pytest.fixture
def fake_xcodebuild(tmp_path):
    """An idle xcodebuild that records its PID and emits one line before sleeping."""
    tool = tmp_path / "xcodebuild"
    tool.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$$\" > '{tmp_path / 'pid'}'\nprintf 'Compiling FakeTarget\\n'\nexec sleep 300\n")
    tool.chmod(0o755)
    return tmp_path
