#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True

if __name__ == "__main__":
    try:
        from dan.hooks.provenance.main import main
        from dan.program.hooks import session
        sys.exit(main(session()))
    except ImportError:
        if globals().get("_codex_dispatch"):
            raise
        sys.exit(0)
    except Exception:
        sys.exit(0)
