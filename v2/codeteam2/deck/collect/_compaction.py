"""_compaction: whether a transcript record is a compaction boundary."""


def _compaction(rec):
    return rec.get("type") == "system" and rec.get("subtype") == "compact_boundary"
