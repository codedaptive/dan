#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True

if __name__ == "__main__":
    try:
        from dan.hooks.provenance.main import main
        from dan.program.hooks import session
        sys.exit(main(session()))
    except Exception:
        sys.exit(0)
