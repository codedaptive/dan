"""Review batches."""
from collections.abc import Callable, Hashable, Iterable, Mapping
from dan.model.records import QueueEntry


def batch_causes(group: list[tuple[Hashable, dict]], key: Hashable, files: list[str], conflicted: set,
                 members: Callable[[dict], list[tuple[str, str]]]) -> list[str]:
    """The work orders (members(entry)) of the entries ahead of key in group, not conflicted themselves, whose
    "files" include one of files."""
    causes = []
    for earlier, entry in group:
        if earlier == key:
            break
        if earlier not in conflicted and set(files) & set(entry.get("files", [])):
            causes += [wo for wo, _ in members(entry)]
    return causes


def batch_slow_entry(flag: dict | None, entries: list[dict], step_owner: Callable[[str], str]) -> dict:
    """The entry of entries the slow-tests report names: step_owner resolves the zone of flag["steps"][0] (slowest
    first); the widest entry whose "zones" holds it, earlier on a tie; else, or without steps, entries[0]."""
    if not flag or not flag.get("steps"):
        return entries[0]
    zone = step_owner(flag["steps"][0]["step"])
    reaching = [entry for entry in entries if zone in entry.get("zones", [])]
    return max(reaching, key=lambda entry: len(entry["zones"]), default=entries[0])


def ready_batch(items: list[tuple[Hashable, QueueEntry]]) -> tuple[Hashable | None, list[Hashable]]:
    """items: (key, entry) in the order queue-run takes them (priority, then queue order, D575; sorted by
    advance_queue, not here). Ready: not held and reviewed "land". (the first ready key without the owed
    mark, []) when there is one; else (None, every ready key, in input order)."""
    ready = [(key, entry) for key, entry in items if not entry.get("hold") and entry.get("review") == "land"]
    alone = next((key for key, entry in ready if entry.get("integration") != "owed"), None)
    if alone is not None:
        return alone, []
    return None, [key for key, _ in ready]


def entry_priority(recs: Iterable[Mapping], severity: Mapping[str, int]) -> int:
    """recs: the entry's work order records; severity: finding id to severity. An id missing from severity, or whose
    severity is not an int, is unknown and does not count."""
    known = [severity[fid] for rec in recs for fid in rec.get("fixes") or []
             if isinstance(severity.get(fid), int)]
    if any(level in (1, 2) for level in known):
        return 0
    return 2 if known and all(level == 3 for level in known) else 1


def batch_tree(base: str, entries: list[tuple[Hashable, list[tuple[str, str]]]],
               merge_one: Callable[[str, str, str], tuple[str | None, list[str]]],
               conflict: Callable[[Hashable, list[str], str], None]) -> tuple[str, list[Hashable]]:
    """entries: (key, [(wo, tip), ...]). merge_one(cur, wo, tip) gives (merge commit, []) or (None, conflicting
    files); conflict(key, files, wo) is told of a conflicting entry. Returns (the last merge commit, or base when none
    merged; the keys of the entries merged whole, in order)."""
    cur, kept = base, []
    for key, members in entries:
        start = cur
        for wo, tip in members:
            commit, files = merge_one(cur, wo, tip)
            if commit is None:
                conflict(key, files, wo)
                cur = start
                break
            cur = commit
        else:
            kept.append(key)
    return cur, kept
