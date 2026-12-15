#!/usr/bin/env python3
import sys

if __name__ == "__main__":
    from dan.hooks.agent_effort_guard.main import main
    from dan.program.hooks import session
    sys.exit(main(sys.stdin, session))
