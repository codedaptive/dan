#!/usr/bin/env python3
import sys

if __name__ == "__main__":
    from dan.hooks.agent_effort_guard.main import main
    from dan.paths.dirty_folders import dirty_folders
    from dan.program.hooks import session
    sys.exit(main(sys.stdin, session, dirty_folders=dirty_folders))
