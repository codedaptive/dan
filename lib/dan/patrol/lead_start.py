"""lead_start: running request leads started over 4 hours ago."""
import json
from collections.abc import Iterable, Set
from pathlib import Path

from dan.patrol.lead_state import ALIVE, lead_state
from dan.team.entries import directory
from dan.timefmt.epoch import epoch


def lead_start(files, records: Iterable[dict], st: dict, now: float, held: Set[str] = frozenset()) -> list[str]:
    flags = []
    for rec in records:
        try:
            zone, tree = rec["zone"], rec["tree"]
            if zone in held or not directory(files, Path(tree)):
                continue
            lead = lead_state(files, st.get(zone, {}), [tree])
            if not lead or lead["state"] not in ALIVE:
                continue
            start = epoch(json.loads(next(iter(files.lines(
                Path(st[zone]["transcript"]).with_suffix("") / "subagents" / f"agent-{lead['id']}.jsonl",
                errors="replace")), "")).get("timestamp"))
            if start is not None and now - start > 4 * 3600:
                flags.append(f"{zone}: OLD LEAD on {rec['wo']}, started over 4 h ago")
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
            continue
    return flags
