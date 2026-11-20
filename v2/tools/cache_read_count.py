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
from typing import Callable

# A loop delivery, plain or pasted into the prompt box (herdr types long prompts as pasted content).
_PROMPT = re.compile(r"\s*(?:<pasted_content[^>]*>\s*)?(\[codeteam\].*)", re.S)
# What codeteam-land's notify sends: Kong's Stage 3 review of one landing (stage3_request) and Nagatha's review after
# landing; a delivery bundling several messages carries the same header lines inside it.
_MARKED = re.compile(r"#\d+ REQUEST from codeteam to [^:\n]+:\n(?:Stage 3 review before landing: |Review after landing \()")
# Claude Code records a typed /clear as a command-name record; a bare "/clear" is accepted too.
_CLEAR = re.compile(r"\s*(?:/clear\s*$|<command-name>/clear</command-name>)")


def count(records: list[dict], is_ask: Callable[[dict], bool]) -> list[dict]:
    """Segments of one transcript's records in file order: a lead-in when records come before the first ask, then
    one per ask. Each holds the ask's timestamp and first line, its assistant calls and their summed cache reads.
    Claude Code writes one assistant record per content block, so records sharing a message id are one call."""
    segments = []
    seen = set()
    for record in records:
        if record.get("type") == "user" and is_ask(record):
            segments.append({"lead_in": False, "timestamp": record.get("timestamp"),
                             "first_line": _first_line(_text(record)), "calls": 0, "cache_read_input_tokens": 0})
            continue
        if not segments:
            segments.append({"lead_in": True, "timestamp": None, "first_line": None, "calls": 0,
                             "cache_read_input_tokens": 0})
        if record.get("type") != "assistant":
            continue
        message = record.get("message", {})
        mid = message.get("id")
        if mid is not None and mid in seen:
            continue
        seen.add(mid)
        segments[-1]["calls"] += 1
        segments[-1]["cache_read_input_tokens"] += (message.get("usage") or {}).get("cache_read_input_tokens", 0)
    return segments


def _text(record: dict) -> str:
    content = record.get("message", {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _first_line(text: str) -> str:
    prompt = _PROMPT.match(text)
    return (prompt.group(1) if prompt else text.strip()).split("\n", 1)[0]


def _marked_ask(record: dict) -> bool:
    prompt = _PROMPT.match(_text(record))
    return bool(prompt and _MARKED.search(prompt.group(1)))


def _after_clear() -> Callable[[dict], bool]:
    """The AFTER rule: a /clear arms it, and the next [codeteam] prompt is the ask. One per transcript."""
    armed = False

    def is_ask(record: dict) -> bool:
        nonlocal armed
        text = _text(record)
        if _CLEAR.match(text):
            armed = True
            return False
        if armed and _PROMPT.match(text):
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
