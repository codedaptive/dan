"""codeteam2 deck [teams...] [--json] [--pane] [--web [--port N]] [--interval S] [--threshold K=V ...]

--json prints one snapshot and exits; --pane puts the live deck in herdr's `deck` workspace; --web serves the same
deck as a page at http://127.0.0.1:PORT/ (default 8770) until Ctrl-C; with none of them, the live curses screen runs
here. Motion overlays run between refreshes (CSS motion on the page); --no-motion, non-empty NO_MOTION, or
TERM=dumb disables them. The deck reads only (collect, model and render do the work), apart from --pane,
which creates or reuses herdr's `deck` workspace and pane, and the live deck (curses, or --web), which writes the
disk scanner's disk.json cache and the error log ($CODETEAM_DECK_LOG, else ~/Library/Logs/codeteam-deck.log);
this file wires them to the terminal.
"""
import argparse
import json
import os
import subprocess

from ..herdr import Herdr, HerdrError
from ..team import CODETEAM2, CT_HOME
# _follow_teams, _log and _refresh are server/'s too: it reads them through this module.
from ._follow_teams import _follow_teams  # noqa: F401
from ._live import _live
from ._log import _log  # noqa: F401
from ._refresh import _refresh  # noqa: F401

DECK = "deck"


def _parse(argv):
    ap = argparse.ArgumentParser(prog="codeteam2 deck", description=__doc__.strip().splitlines()[0])
    ap.add_argument("teams", nargs="*", help="team products to show (default: every manifest in teams/, and each "
                                             "~/devlop/team-<x> that keeps its own in design/*/teams/<x>.toml)")
    ap.add_argument("--json", action="store_true", help="print one snapshot as JSON and exit")
    ap.add_argument("--pane", action="store_true", help="run the deck in herdr's `deck` workspace and pane")
    ap.add_argument("--web", action="store_true", help="serve the deck as a page at http://127.0.0.1:PORT/")
    ap.add_argument("--port", type=int, default=8770,
                    help="--web's port; it binds 127.0.0.1 only (default 8770)")
    ap.add_argument("--no-motion", action="store_true", help="keep the live deck still")
    ap.add_argument("--interval", type=float, default=2.0, help="seconds between refreshes (default 2)")
    ap.add_argument("--threshold", action="append", default=[], metavar="K=V",
                    help="override an alert threshold, e.g. disk_red_gb=20 (repeatable)")
    return ap.parse_args(argv)


def _thresholds(pairs):
    """K=V pairs over model.THRESHOLDS, or None without any; an unknown key or a non-number exits with usage."""
    if not pairs:
        return None
    from . import model
    out = dict(model.THRESHOLDS)
    for pair in pairs:
        key, _, value = pair.partition("=")
        if key not in out:
            raise SystemExit(f"codeteam2 deck: unknown threshold {key!r} (known: {', '.join(out)})")
        try:
            out[key] = float(value)
        except ValueError:
            raise SystemExit(f"codeteam2 deck: threshold {key} needs a number, got {value!r}") from None
    return out


def _pane(teams, no_motion=False):
    """Reuse or create the `deck` workspace and its `deck` pane, then run the deck in it. Nothing else."""
    herdr = Herdr("codeteam")
    try:
        workspace = next((w for w in herdr.run("workspace", "list", timeout=10).get("workspaces", [])
                          if w.get("label") == DECK), None)
        if workspace is None:
            wid = herdr.workspace_create(str(CT_HOME), DECK)["workspace"]["workspace_id"]
        else:
            wid = workspace["workspace_id"]
        panes = herdr.run("pane", "list", "--workspace", wid, timeout=10).get("panes", [])
        running = next((p for p in panes if p.get("label") == DECK), None)
        if running:
            print(f"deck already running in pane {running['pane_id']}")
            return 0
        if not panes:
            print(f"herdr: workspace {wid} has no pane to run the deck in")
            return 1
        herdr.pane_rename(panes[0]["pane_id"], DECK)
        herdr.pane_run(panes[0]["pane_id"], " ".join([str(CODETEAM2), "deck", *teams,
                                                    *(["--no-motion"] if no_motion else [])]))
    except (HerdrError, subprocess.TimeoutExpired, OSError) as e:
        print(f"herdr: {e}")
        return 1
    return 0


def main(argv):
    args = _parse(argv)
    if args.pane:
        return _pane(args.teams, args.no_motion)
    thresholds = _thresholds(args.threshold)
    if args.web:
        from . import motion
        from .server.serve import serve
        return serve(args.teams, port=args.port, interval=args.interval, thresholds=thresholds,
                     motion_on=motion.enabled(args.no_motion, os.environ))
    if args.json:
        from . import collect
        print(json.dumps(collect.collect(args.teams, thresholds=thresholds)))
        return 0
    import curses
    from . import motion
    curses.wrapper(_live, args.teams, args.interval, thresholds, motion.enabled(args.no_motion, os.environ))
    return 0
