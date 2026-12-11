"""A tmutil that does nothing, for the front of PATH: Time Machine is a live OS service, in no zone (S-33), so an
integration test stands it in with a stub. bin/codeteam-land's team_env runs `tmutil addexclusion` on each team tmp
folder it makes, and the real one can take seconds."""
from pathlib import Path


def stub_tmutil(folder: Path) -> str:
    """Write an executable tmutil that exits 0 into folder and return folder, to put first on PATH."""
    folder.mkdir(parents=True, exist_ok=True)
    tool = folder / "tmutil"
    tool.write_text("#!/bin/sh\nexit 0\n")
    tool.chmod(0o755)
    return str(folder)
