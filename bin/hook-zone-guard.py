#!/usr/bin/env python3
import os
import sys

if __name__ == "__main__":
    try:
        from dan.paths.env_name import env_name
    except ImportError:
        raise SystemExit(0)

    if os.environ.get(env_name("CODETEAM_SESSION")):
        from dan.hooks.zone_guard.log import log
        from dan.hooks.zone_guard.main import main
        from dan.program.hooks import session
        ctx = session()
        try:
            main(ctx, sys.argv[1] if len(sys.argv) > 1 else "")
        except Exception as error:
            log(ctx, "error_fail_open", f"{type(error).__name__}: {error}")
