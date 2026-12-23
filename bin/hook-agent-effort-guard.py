#!/usr/bin/env python3
import sys

SHARED_DIRTY_FOLDERS_CHECK = None

if __name__ == "__main__":
    from dan.hooks.agent_effort_guard.main import main
    from dan.program.hooks import session
    sys.exit(main(sys.stdin, session, dirty_folders=SHARED_DIRTY_FOLDERS_CHECK))
