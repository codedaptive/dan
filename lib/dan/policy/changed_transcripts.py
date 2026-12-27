from collections.abc import Hashable, Mapping


def changed_transcripts(stats: Mapping[Hashable, tuple], seen: Mapping[Hashable, tuple]) -> tuple[list, dict]:
    """(to_read, next_seen) for one pass over transcripts: stats is the caller's signature, (size, mtime_ns), of each
    file now; seen is the previous pass's next_seen. to_read is each key of stats whose signature is new or changed,
    in stats' order; next_seen is stats, so a file gone since drops out."""
    return [key for key, sig in stats.items() if seen.get(key) != sig], dict(stats)
