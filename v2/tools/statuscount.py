"""Prints one team's status counts over a window as markdown tables: Orc<->Designer messages, coordinator<->lead
traffic, and token use of its main sessions and their subagents. Reads only; writes nothing.
Channel-log times are local with no offset and are read with the machine's UTC offset at run time, so a window that
spans a daylight-saving change can place log lines up to an hour off; the store and transcripts carry offsets and
are exact.
Run: python3 -I v2/tools/statuscount.py --team <team> [--from ISO] [--to ISO] [--hours 24] [--manifest PATH]
     [--team-root PATH] [--projects PATH] [--home PATH]"""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

# python3 -I leaves the script's own folder off sys.path, and the status_counts package lives beside this file.
_TOOLS = str(Path(__file__).resolve().parent)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

from status_counts.render_tables import render_tables  # noqa: E402
from status_counts.team_counts import team_counts  # noqa: E402
from status_counts.when import when  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--team", required=True)
    parser.add_argument("--from", dest="start", type=_moment)
    parser.add_argument("--to", dest="end", type=_moment)
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--team-root", type=Path)
    parser.add_argument("--projects", type=Path)
    parser.add_argument("--home", type=Path)
    args = parser.parse_args(argv)
    home = args.home or Path.home()
    end = args.end or datetime.now(timezone.utc)
    print(render_tables(team_counts(
        args.team,
        args.team_root or home / "devlop" / f"team-{args.team}",
        args.manifest or Path(__file__).resolve().parents[2] / "teams" / f"{args.team}.toml",
        args.projects or home / ".claude" / "projects",
        args.start or end - timedelta(hours=args.hours),
        end,
        datetime.now().astimezone().tzinfo,
        home,
    )), end="")
    return 0


def _moment(text: str) -> datetime:
    moment = when(text, timezone.utc)
    if moment is None:
        raise argparse.ArgumentTypeError(f"not a date and time: {text!r}")
    return moment


if __name__ == "__main__":
    sys.exit(main())
