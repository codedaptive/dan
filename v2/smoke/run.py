#!/usr/bin/env python3
"""A repeatable codeteam v2 smoke run (phase 6): a fresh made-up project, a fresh team, one task,
checked end to end. Never touches a real repo or team.

    python3 v2/smoke/run.py [--name smokerun] [--keep] [--timeout 1200]

1. Makes ~/.local/state/codeteam/sandbox/<name>-project (two zones whose specs are ahead of the code) and a local
   bare repo as its origin; writes v2/teams/<name>.toml (lab mode, lane cap 1, Haiku lanes).
2. codeteam v1 `init` (worktrees, roles), then `codeteam2 up` (herdr workspace, Orc, the loop).
3. Sends the orchestrator smoke task 1 as Bob, and waits for its DONE (or ANSWER) to Bob.
4. Checks: the full test suite passes on main, main has new commits, every message was delivered.
5. Prints PASS or FAIL with the evidence; `--keep` leaves the team running, else `codeteam2 down --close`.

The steps are in smoke_run/ beside this file; this file is the entry and its arguments.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from smoke_run import run_smoke


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="smokerun")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--herdr-session", default="codeteam",
                    help="the herdr session the team runs in (a separate one keeps a test away from real teams)")
    ap.add_argument("--factory", action="store_true",
                    help="exchange -> integration -> main, with review on exchange and promotion from integration")
    run_smoke(ap.parse_args())


if __name__ == "__main__":
    main()
