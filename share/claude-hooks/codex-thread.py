#!/usr/bin/env python3
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True

if __name__ == "__main__":
    if not os.environ.get("CODETEAM_SESSION"):
        from missing_session import missing_session
        missing_session()
        sys.exit(0)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
    from dan.hooks.codex_thread import codex_thread
    from dan.hooks.zone_guard.log import log
    from dan.program.hooks import session

    ctx = session()
    try:
        codex_thread(ctx)
    except (Exception, SystemExit) as error:
        log(ctx, "error", f"codex-thread: {type(error).__name__}: {error}")
