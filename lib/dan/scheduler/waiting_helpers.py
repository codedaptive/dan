"""waiting_helpers: a session's helper agents waiting on an old API request (SPEC-api-retry-wait §4)."""
from pathlib import Path

from dan.policy.changed_transcripts import changed_transcripts
from dan.policy.read_budget import ReadBudget
from dan.team.helper_meta import helper_meta
from dan.transcripts.read_tail import read_tail

from .model_family import model_family
from .pending_from_lines import pending_from_lines
from .pending_request import PENDING_TAIL


def _top(files, folder, agent):
    """The session's own helper that `agent` runs under: parentAgentId followed until a meta has none."""
    seen = {agent}
    while (parent := helper_meta(files, folder, agent).get("parentAgentId")) and parent not in seen:
        seen.add(parent)
        agent = parent
    return agent


def _signatures(files, folder, started_at):
    stats = {}
    for path in files.glob(folder, "agent-*.jsonl"):
        try:
            info = files.info(path)
        except OSError:
            continue
        if started_at is None or info.mtime >= started_at:
            stats[path] = (info.size, info.mtime_ns)
    return stats


def _pending(files, folder, started_at, reads, deferred):
    """Cache only successful reads, including those that found no pending request."""
    stats = _signatures(files, folder, started_at)
    seen, known = reads.get(("pending", folder), ({}, {}))
    to_read, seen = changed_transcripts(stats, seen)
    known = {path: known[path] for path in stats.keys() - to_read}
    for path in to_read:
        if not ReadBudget.charge(reads, min(stats[path][0], PENDING_TAIL)):
            if deferred is not None:
                deferred.add(path.stem.removeprefix("agent-"))
            del seen[path]
            continue
        lines = read_tail(files, path, PENDING_TAIL)
        if lines is None:
            del seen[path]
            continue
        known[path] = pending_from_lines(lines)
    reads["pending", folder] = seen, known
    return known


def waiting_helpers(files, transcript, started_at, now, older_than=900, reads=None, deferred=None) -> list[dict]:
    """Return helpers waiting longer than older_than since this start, sorted by id. Reuse unchanged tails in
    reads and report ids skipped for lack of budget in deferred."""
    folder = Path(transcript).with_suffix("") / "subagents"
    found = []
    for path, pending in _pending(files, folder, started_at, {} if reads is None else reads, deferred).items():
        if pending is None or pending[0] is None or now - pending[0] <= older_than:
            continue
        agent = path.name[len("agent-"):-len(".jsonl")]
        top = _top(files, folder, agent)
        found.append({"id": agent, "description": helper_meta(files, folder, agent).get("description", ""),
                      "since": pending[0], "family": model_family(pending[1]), "top": top,
                      "top_description": helper_meta(files, folder, top).get("description", "")})
    return sorted(found, key=lambda h: h["id"])
