"""Decide a failed batch from its record: who goes back, who lands (rule 13, Bob 2026-11-17; D554, creator #4663).

Bob, via the creator: "no bisecting a failed batch. Find the culprit from the record: the failing test's file:line and
its call path (stack plus CodeGraph callees), matched against each entry's diff. That entry goes back to its zone and
the rest land. Re-running parts of the batch to find it is ruled out." Each entry's diff is its members' diffs from
the batch's base (integration's tip) merged; the failing steps' frames come from the run (queue_batch). When no entry
matches, rule 13's "the rest of the batch stands" holds for all of them: every entry lands and the failure becomes
a fix finding for the zone that owns the failing test (batch_fix_finding).
"""

from pathlib import Path

from codeteam_batch_culprits import batch_culprits
from codeteam_batch_fix_finding import batch_fix_finding
from codeteam_batch_landed import batch_landed
from codeteam_batch_send_back import batch_send_back
from codeteam_diff_ranges import diff_ranges


def _entry_changes(team, land, entry: dict, base: str) -> dict[str, list[tuple[int, int]]]:
    """The entry's changed ranges per file over all its members; a file one member deleted stays whole ([])."""
    changes: dict[str, list[tuple[int, int]]] = {}
    for _, tip in land.entry_members(entry):
        for path, ranges in diff_ranges(land.out(team.repo, "diff", "-U0", f"{base}...{tip}")).items():
            whole = path in changes and not changes[path] or not ranges
            changes[path] = [] if whole else changes.get(path, []) + ranges
    return changes


def _failing_frames(results: list[dict]) -> list[list]:
    """The "frames" of every step that did not pass, in order, each once."""
    frames = []
    for result in results:
        if result["outcome"] == "PASS":
            continue
        for frame in result.get("frames", []):
            if frame not in frames:
                frames.append(frame)
    return frames


def batch_verdict(team, land, kept: list[tuple[Path, dict]], run: dict) -> bool:
    """Send back the entries of kept that the failing steps' frames match, land the rest; land_entry's refusal gives
    False. `land`: codeteam-land's names."""
    culprits = batch_culprits(_failing_frames(run["results"]), {str(path): _entry_changes(team, land, entry, run["base"])
                                       for path, entry in kept})
    for item in kept:
        if str(item[0]) in culprits:
            batch_send_back(team, land, item, run, culprits[str(item[0])])
    landed = batch_landed(team, land, [item for item in kept if str(item[0]) not in culprits], run)
    if not culprits:
        batch_fix_finding(team, land, kept, run)
    return landed
