"""xcodebuild_watch.py <tool> [args]: the entry codeteam-slot execs for a gated xcodebuild. Puts bin/ and share/ on
sys.path and exits with the watch's result."""
from pathlib import Path
import sys

BIN = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BIN.parent / "share"))
sys.path.insert(0, str(BIN))

from buildq.slot.watch_build import watch_build  # noqa: E402

sys.exit(watch_build(sys.argv[1], sys.argv[2:]))
