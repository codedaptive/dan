#!/usr/bin/env python3
import sys

if __name__ == "__main__":
    try:
        from dan.hooks.review_record.main import main
        from dan.program.hooks import session
        sys.exit(main(session()))
    except Exception:
        sys.exit(0)
