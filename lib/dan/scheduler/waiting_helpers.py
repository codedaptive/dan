"""waiting_helpers: a session's helper agents waiting on an old API request (SPEC-api-retry-wait §4)."""
from pathlib import Path

from dan.policy.changed_transcripts import changed_transcripts
from dan.team.helper_meta import helper_meta

from .model_family import model_family
from .pending_request import pending_request


def _top(files, folder, agent):
    """The session's own helper that `agent` runs under: parentAgentId followed until a meta has none."""
    seen = {agent}
    while (parent := helper_meta(files, folder, agent).get("parentAgentId")) and parent not in seen:
        seen.add(parent)
        agent = parent
    return agent


def waiting_helpers(files, transcript, started_at, now, older_than=900, reads=None):
    """Each helper of the session transcript `<dir>/<sid>.jsonl` (`<dir>/<sid>/subagents/agent-<id>.jsonl`) written
    at or after `started_at` (None: any) whose last record is an api-request more than `older_than` seconds before
    `now`, as {id, description, since, family, top, top_description}, sorted by id. A helper whose file vanishes
    between the glob and its stat or read is left out. `reads` (None: no cache) is the caller's dict, kept between
    calls: a helper whose size and mtime have not changed since the last call is not read again."""
    folder = Path(transcript).with_suffix("") / "subagents"
    stats = {}
    for path in files.glob(folder, "agent-*.jsonl"):
        try:
            info = files.info(path)
        except OSError:
            continue
        if started_at is None or info.mtime >= started_at:
            stats[path] = (info.size, info.mtime_ns)
    reads = {} if reads is None else reads
    seen, known = reads.get(("pending", folder), ({}, {}))
    to_read, seen = changed_transcripts(stats, seen)
    known = {path: known.get(path) for path in stats} | {path: pending_request(files, path) for path in to_read}
    reads["pending", folder] = seen, known
    found = []
    for path, pending in known.items():
        if pending is None or pending[0] is None or now - pending[0] <= older_than:
            continue
        agent = path.name[len("agent-"):-len(".jsonl")]
        top = _top(files, folder, agent)
        found.append({"id": agent, "description": helper_meta(files, folder, agent).get("description", ""),
                      "since": pending[0], "family": model_family(pending[1]), "top": top,
                      "top_description": helper_meta(files, folder, top).get("description", "")})
    return sorted(found, key=lambda h: h["id"])
