#!/usr/bin/env python3
import os
import sys

sys.dont_write_bytecode = True

if __name__ == "__main__":
    from dan.paths.env_name import env_name

    if os.environ.get(env_name("CODETEAM_MANIFEST")):
        from dan.hooks.harness_guard.main import main
        from dan.program.hooks import session
        sys.exit(main(session()))
