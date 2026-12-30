#!/usr/bin/env python3
import sys

if __name__ == "__main__":
    from dan.hooks.agent_effort_guard.main import main
    from dan.landing.publication.reader import publication_reader
    from dan.program.hooks import lead_dirty_folders, session
    sys.exit(main(sys.stdin, session, dirty_folders=lead_dirty_folders(publication_reader)))
