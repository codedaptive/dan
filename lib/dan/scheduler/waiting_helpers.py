"""waiting_helpers: a session's helper agents waiting on an old API request (SPEC-api-retry-wait §4)."""
from pathlib import Path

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


def waiting_helpers(files, transcript, started_at, now, older_than=900):
    """Each helper of the session transcript `<dir>/<sid>.jsonl` (`<dir>/<sid>/subagents/agent-<id>.jsonl`) written
    at or after `started_at` (None: any) whose last record is an api-request more than `older_than` seconds before
    `now`, as {id, description, since, family, top, top_description}, sorted by id. A helper whose file vanishes
    between the glob and its stat or read is left out."""
    folder = Path(transcript).with_suffix("") / "subagents"
    found = []
    for path in files.glob(folder, "agent-*.jsonl"):
        try:
            if started_at is not None and files.info(path).mtime < started_at:
                continue
        except OSError:  # the helper's file went between the glob and the stat
            continue
        pending = pending_request(files, path)
        if pending is None or pending[0] is None or now - pending[0] <= older_than:
            continue
        agent = path.name[len("agent-"):-len(".jsonl")]
        top = _top(files, folder, agent)
        found.append({"id": agent, "description": helper_meta(files, folder, agent).get("description", ""),
                      "since": pending[0], "family": model_family(pending[1]), "top": top,
                      "top_description": helper_meta(files, folder, top).get("description", "")})
    return sorted(found, key=lambda h: h["id"])
