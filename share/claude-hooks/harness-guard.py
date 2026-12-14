#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))
sys.dont_write_bytecode = True

if __name__ == "__main__" and os.environ.get("CODETEAM_MANIFEST"):
    from dan.program.hooks import session
    from dan.hooks.harness_guard.main import main
    sys.exit(main(session()))
