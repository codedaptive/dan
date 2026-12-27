"""codeteam2 deck [teams...] [--json] [--pane] [--web [--port N]] [--interval S] [--threshold K=V ...]

--json prints one snapshot and exits; --pane runs the live deck in an hc terminal; --web serves the same
deck as a page at http://127.0.0.1:PORT/ (default 8770) until Ctrl-C; with none of them, the live curses screen runs
here. Motion overlays run between refreshes (CSS motion on the page); --no-motion, non-empty NO_MOTION, or
TERM=dumb disables them. The deck reads only (collect, model and render do the work), apart from --pane,
which starts or reuses the deck's hc terminal, and the live deck (curses, or --web), which writes the
error log ($CODETEAM_DECK_LOG, else ~/Library/Logs/codeteam-deck.log); this file wires them to the terminal.
"""
import argparse
import json
import os
import shutil
from pathlib import Path

from dan.deck.deck_terminal import deck_terminal
from dan.deck.live import live
from dan.deck.collect import snapshot
from dan.deck.enabled import enabled
from dan.deck.model.derive import THRESHOLDS

from .deck_ports import deck_ports


def _parse(argv):
    ap = argparse.ArgumentParser(prog="codeteam2 deck", description=__doc__.strip().splitlines()[0])
    ap.add_argument("teams", nargs="*", help="team products to show (default: for each team x, the first of "
                                             "~/devlop/team-x/team/manifest/x.toml, teams/x.toml, "
                                             "team-x/design/*/teams/x.toml)")
    ap.add_argument("--json", action="store_true", help="print one snapshot as JSON and exit")
    ap.add_argument("--pane", action="store_true", help="run the deck in an hc terminal")
    ap.add_argument("--web", action="store_true", help="serve the deck as a page at http://127.0.0.1:PORT/")
    ap.add_argument("--port", type=int, default=8770,
                    help="--web's port; it binds 127.0.0.1 only (default 8770)")
    ap.add_argument("--no-motion", action="store_true", help="keep the live deck still")
    ap.add_argument("--interval", type=float, default=2.0, help="seconds between refreshes (default 2)")
    ap.add_argument("--threshold", action="append", default=[], metavar="K=V",
                    help="override an alert threshold, e.g. disk_red_gb=20 (repeatable)")
    return ap.parse_args(argv)


def _thresholds(pairs):
    """K=V pairs over THRESHOLDS, or None without any; an unknown key or a non-number exits with usage."""
    if not pairs:
        return None
    out = dict(THRESHOLDS)
    for pair in pairs:
        key, _, value = pair.partition("=")
        if key not in out:
            raise SystemExit(f"codeteam2 deck: unknown threshold {key!r} (known: {', '.join(out)})")
        try:
            out[key] = float(value)
        except ValueError:
            raise SystemExit(f"codeteam2 deck: threshold {key} needs a number, got {value!r}") from None
    return out


def main(argv):
    args = _parse(argv)
    if args.pane:
        from dan.adapters.hc_core import HcServer
        binary = shutil.which("hc") or str(Path.home() / ".local/bin/hc")
        return deck_terminal(deck_ports(), HcServer(binary, os.environ, {}), print, args.teams, args.no_motion)
    thresholds = _thresholds(args.threshold)
    if args.web:
        from .deck_serve import serve
        return serve(args.teams, port=args.port, interval=args.interval, thresholds=thresholds,
                     motion_on=enabled(args.no_motion, os.environ))
    if args.json:
        print(json.dumps(snapshot.collect(deck_ports(), args.teams, thresholds=thresholds)))
        return 0
    import curses
    curses.wrapper(live, curses, deck_ports(), snapshot, args.teams, args.interval, thresholds, enabled(args.no_motion, os.environ))
    return 0
