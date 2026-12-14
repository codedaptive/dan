#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))

if __name__ == "__main__":
    from dan.program.hooks import session
    from dan.hooks.agent_effort_guard.main import main
    sys.exit(main(sys.stdin, session))
