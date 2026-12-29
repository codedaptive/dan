#!/usr/bin/env python3
import os
import sys
import time
from pathlib import Path


def _log_import_error(error: ImportError) -> None:
    home = os.environ.get("HOME")
    if home == "":
        return
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    lane = os.environ.get("CODETEAM_SESSION", "")
    zone = os.environ.get("CODETEAM_ZONE", "").strip().strip("/")
    why = f"{type(error).__name__}: {error}"
    try:
        path = Path(home or Path.home()) / ".claude/audit/hook-events.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as log_file:
            log_file.write(f"{ts} | zone-guard | lane={lane} | zone={zone} | result=error_fail_open | {why[:300]}\n")
    except (OSError, RuntimeError, KeyError):
        pass


if __name__ == "__main__":
    try:
        from dan.paths.env_name import env_name
    except ImportError as error:
        if globals().get("_codex_dispatch"):
            raise
        _log_import_error(error)
        raise SystemExit(0)

    if os.environ.get(env_name("CODETEAM_SESSION")):
        from dan.hooks.zone_guard.log import log
        from dan.hooks.zone_guard.main import main
        from dan.program.hooks import session
        ctx = session()
        try:
            main(ctx, sys.argv[1] if len(sys.argv) > 1 else "")
        except ImportError as error:
            if globals().get("_codex_dispatch"):
                raise
            log(ctx, "error_fail_open", f"{type(error).__name__}: {error}")
        except Exception as error:
            log(ctx, "error_fail_open", f"{type(error).__name__}: {error}")
