"""build_hooks: hooks/effort-ladders.json (the shipped sessions' effort ladders) and hooks/settings.json (the env
and hook entries a team's settings need), from the catalog."""
import csv
import json
from pathlib import Path

from export_agents.scrub_at import scrub_at

LADDERS = "effort/ladders.csv"


def build_hooks(catalog: Path, constants: dict, sessions: set[str],
                personas: dict[str, str | None]) -> tuple[dict, list[str]]:
    """Returns ({"hooks/effort-ladders.json": ..., "hooks/settings.json": ...}, drop notes). The ladders keep the rows of
    the given session roles as {role: {model: {level: {mode, text}}}}, each text scrubbed. settings.json is
    {"env", "hooks", "guard_hooks"} from generate.py's REQUIRED_ENV, REQUIRED_HOOKS and GUARD_HOOKS; each hook is
    {"event", "matcher", "script", "timeout"}, the script by name with its arguments and no path."""
    ladders, notes = {}, []
    with open(Path(catalog) / LADDERS, newline="") as fh:
        reader = csv.DictReader(fh)
        start = reader.line_num + 1
        for row in reader:
            if row["role"] in sessions:
                text, found = scrub_at(row["text"], personas, LADDERS, start)
                notes += found
                ladders.setdefault(row["role"], {}).setdefault(row["model"], {})[row["level"]] = {
                    "mode": row["mode"], "text": text.strip()}
            start = reader.line_num + 1
    settings = {"env": constants["REQUIRED_ENV"], "hooks": _hooks(constants["REQUIRED_HOOKS"]),
                "guard_hooks": _hooks(constants["GUARD_HOOKS"])}
    return {"hooks/effort-ladders.json": (json.dumps(ladders, indent=1) + "\n", [LADDERS]),
            "hooks/settings.json": (json.dumps(settings, indent=2) + "\n", ["generate.py"])}, notes


def _hooks(table: list[tuple]) -> list[dict]:
    """generate.py's (event, matcher, script) rows as hook entries; the zone guard's stop gets 15 s, as there."""
    return [{"event": event, "matcher": matcher, "script": script,
             "timeout": 15 if script == "zone-guard.py stop" else 10} for event, matcher, script in table]
