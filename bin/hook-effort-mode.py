#!/usr/bin/env python3
import sys

if __name__ == "__main__":
    from dan.hooks.effort_mode.main import main
    from dan.program.hooks import session
    sys.exit(main(sys.stdin, session))
