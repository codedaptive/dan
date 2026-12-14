#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))

if __name__ == "__main__":
    try:
        from dan.program.hooks import session
        from dan.hooks.review_record.main import main
        sys.exit(main(session()))
    except Exception:
        sys.exit(0)
