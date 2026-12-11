host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time

__all__ = ('COMPACT_MARKERS', 'compact_count')

COMPACT_MARKERS = ('"compact_boundary"', '"isCompactSummary":true', '"isCompactSummary": true')


def compact_count(e):
    path = e.get("transcript")
    if not path or not host.Path(path).exists():
        return None
    text = host.Path(path).read_text(errors="replace")
    return sum(text.count(m) for m in host.COMPACT_MARKERS)
