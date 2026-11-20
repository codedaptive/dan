

"""Sums the context a standing session re-reads per marked-kind ask (SPEC tatertot stage 4, 4.1 counting): the
cache_read_input_tokens of its assistant calls, from one ask's delivery to the next. Reads only; writes nothing.
Each <project dir>/*.jsonl is one session's main transcript; <sid>/subagents/ is not read (the spec counts the
session's own calls). The day is a local-time day of the machine running it, cut by each record's timestamp.
BEFORE asks are the landing tool's review asks; --after takes the /clear the loop types before a marked message.
Run: python3 -I v2/tools/cache_read_count.py --day 2026-11-19 [--after] <project dir>..."""
import argparse
from datetime import date, datetime
import json
from pathlib import Path
import re
import sys
from typing import Callable

# python3 -I leaves the script's own folder off sys.path, and count_segments lives beside this file.
_TOOLS = str(Path(__file__).resolve().parent)
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

from count_segments import count  # noqa: E402
from prompt_text import prompt_text  # noqa: E402

# What codeteam-land's notify sends: Kong's Stage 3 review of one landing (stage3_request) and Nagatha's review after
# landing; a delivery bundling several messages carries the same header lines inside it.
_MARKED = re.compile(r"#\d+ REQUEST from codeteam to [^:\n]+:\n(?:Stage 3 review before landing: |Review after landing \()")
# Claude Code records a typed /clear as a command-name record; a bare "/clear" is accepted too.
_CLEAR = re.compile(r"(?:/clear$|<command-name>/clear</command-name>)")


def _marked_ask(record: dict) -> bool:
    text = prompt_text(record)
    return text.startswith("[codeteam]") and bool(_MARKED.search(text))


def _after_clear() -> Callable[[dict], bool]:
    """The AFTER rule: a /clear arms it, and the next [codeteam] prompt is the ask. One per transcript."""
    armed = False

    def is_ask(record: dict) -> bool:
        nonlocal armed
        text = prompt_text(record)
        if _CLEAR.match(text):
            armed = True
            return False
        if armed and text.startswith("[codeteam]"):
            armed = False
            return True
        return False
    return is_ask


def _on_day(record: dict, day: date) -> bool:
    stamp = record.get("timestamp")
    return bool(stamp) and datetime.fromisoformat(stamp).astimezone().date() == day


def _mean(total: int, n: int) -> int:
    return round(total / n) if n else 0


def _print_session(name: str, segments: list[dict]) -> None:
    print(f"## {name}")
    print("| ask at | first line | calls | cache read | per call |")
    print("|---|---|---|---|---|")
    for s in segments:
        line = "(lead-in)" if s["lead_in"] else s["first_line"].replace("|", "/")
        print(f"| {s['timestamp'] or '-'} | {line} | {s['calls']} | {s['cache_read_input_tokens']:,} | "
              f"{_mean(s['cache_read_input_tokens'], s['calls']):,} |")
    asks = [s for s in segments if not s["lead_in"]]
    for label, group in (("asks", asks), ("day", segments)):
        calls = sum(s["calls"] for s in group)
        total = sum(s["cache_read_input_tokens"] for s in group)
        print(f"{name} {label}: segments {len(group)}, cache read {total:,}, per segment "
              f"{_mean(total, len(group)):,}, calls {calls}, per call {_mean(total, calls):,}")
    print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", required=True, type=date.fromisoformat)
    parser.add_argument("--after", action="store_true", help="asks are the [codeteam] prompts after a /clear")
    parser.add_argument("projects", nargs="+", type=Path)
    a = parser.parse_args(argv)
    for project in a.projects:
        for path in sorted(project.glob("*.jsonl")):
            with path.open() as fh:
                records = [r for r in map(json.loads, fh) if _on_day(r, a.day)]
            if records:
                _print_session(f"{project.name}/{path.stem}", count(records, _after_clear() if a.after else _marked_ask))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
