"""Whether a path relative to a worktree's top is one of the lane's own names there: `.claude/`, the
ledger, the cargo target folder, the zone tool's test records and preflight-lookup's plan record.
classify in zone_guard/classify.py calls it to class such a path 'own'."""
import re


def own_name(rel: str) -> bool:
    return (rel.startswith(".claude/") or rel == ".ledger.md" or rel.startswith("cargo-target")
            or re.fullmatch(r"\.test-record-[0-9a-f]+\.(json|listing|listing\.log)", rel) is not None
            or rel == ".test-record-preflight-plan.jsonl")
