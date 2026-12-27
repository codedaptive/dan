from pathlib import Path

from dan.policy.changed_transcripts import changed_transcripts
from dan.ports.files import Files
from dan.team.entries import entries


def lane_read_cost(files: Files, transcript: str, reads: dict | None) -> tuple[int, dict]:
    """Bytes of new or changed helper transcripts and the cache update for a completed lane judgment."""
    if not transcript or reads is None:
        return 0, {}
    folder = Path(transcript).with_suffix("") / "subagents"
    key = ("lane_read_cost", folder)
    stats = {}
    for path in entries(files, folder, "agent-*.jsonl"):
        try:
            info = files.info(path)
        except OSError:
            continue
        stats[path.name] = info.size, info.mtime_ns
    changed, current = changed_transcripts(stats, reads.get(key, {}))
    return sum(current[name][0] for name in changed), {key: current}
