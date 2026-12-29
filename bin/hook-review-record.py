#!/usr/bin/env python3
import sys

if __name__ == "__main__":
    try:
        from dan.hooks.review_record.main import main
        from dan.program.hooks import session
        sys.exit(main(session()))
    except ImportError:
        if globals().get("_codex_dispatch"):
            raise
        sys.exit(0)
    except Exception:
        sys.exit(0)
