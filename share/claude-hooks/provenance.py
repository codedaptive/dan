#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))
sys.dont_write_bytecode = True

if __name__ == "__main__":
    try:
        from dan.program.hooks import session
        from dan.hooks.provenance.main import main
        sys.exit(main(session()))
    except Exception:
        sys.exit(0)
