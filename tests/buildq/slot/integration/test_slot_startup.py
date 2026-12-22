# codechi:test zit
"""Informational requests bypass admission and execute the real tool unchanged."""
import pytest

from dan.buildq.slot.client import command


@pytest.mark.parametrize("name,flag", [("cargo", "--version"), ("swift", "--version"), ("xcodebuild", "-version")])
def test_version_bypasses_queue(ports, tmp_path, name, flag):
    tool = tmp_path / "tools" / name
    ports.files.ensure_folder(tool.parent)
    ports.files.write_text(tool, "executable", mode=0o755)
    ports.env["PATH"] = str(tool.parent)
    assert command(ports, name, [flag]) == [str(tool), flag]
    assert "CODETEAM_SLOT_HELD" not in ports.env
    assert not ports.proc.processes
