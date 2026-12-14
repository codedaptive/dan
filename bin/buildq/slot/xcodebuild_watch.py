"""xcodebuild_watch.py <tool> [args]: the entry codeteam-slot execs for a gated xcodebuild that holds no slot job of
its own (a held call, or one whose job file could not be written). Puts bin/, lib/ and share/ on sys.path, runs the watch
and ends the way xcodebuild did."""
from pathlib import Path
import sys

BIN = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BIN.parent / "share"))
sys.path.insert(0, str(BIN.parent / "lib"))
sys.path.insert(0, str(BIN))

from buildq.slot.exit_like_tool import exit_like_tool  # noqa: E402
from buildq.slot.watch_build import watch_build  # noqa: E402

exit_like_tool(watch_build(sys.argv[1], sys.argv[2:]))
