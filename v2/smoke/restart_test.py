#!/usr/bin/env python3
"""codeteam v2: recovery and rollback on a smoke team kept running (`run.py --keep`), in its own
herdr session so no real team is touched.

    python3 v2/smoke/restart_test.py --name <smoke team> [--timeout 600]

1. Loop death: the loop's pane gets Ctrl-C; `codeteam2 ensure-loop` (what v1's cron wake runs every
   minute) must bring it back.
2. Server restart (a reboot, as far as herdr is concerned): `herdr server stop` for the team's session;
   ensure-loop must start the server, the plugin's startup hook must bring the orchestrator back
   (the team is listed in the plugin's teams.toml with autostart for the test), and a message from Bob
   must get an answer.
3. Rollback: `codeteam2 down` must hand the team back to v1: the up marker gone, the down flag set,
   and v1's `wake --plan` no longer standing aside.

The steps are in smoke_restart/ beside this file; this file is the entry and its arguments.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from smoke_restart import run_restart_test


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--timeout", type=int, default=600)
    run_restart_test(ap.parse_args())


if __name__ == "__main__":
    main()
