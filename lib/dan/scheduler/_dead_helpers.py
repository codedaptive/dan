"""_dead_helpers: the helpers of a session that their records show dead and the session has not been told of
(SPEC-api-retry-wait-2026-12-02 §4.5)."""
from pathlib import Path

from dan.team.first_prompt import first_prompt
from dan.team.helper_meta import helper_meta
from dan.team.helper_state import helper_state

from .waiting_helpers import _top

# States that stay as they are while the helper's transcript is unchanged, so a helper in one is not read again.
FINAL = ("handed back", "dead")


def _dead_helpers(files, rec: dict, transcript) -> list[dict]:
    """Each helper of the session's subagents folder newly found dead, marked `dead_named` in rec["helpers"][id], as
    {id, description, folder, last_at, last_what, top, top_description}; left out of the list (but marked): one its
    session stopped (TaskStop), and one the session's first prompt since rec["starting_at"] names. A helper recorded
    handed back or dead with an unchanged transcript mtime is not read again."""
    folder = Path(transcript).with_suffix("") / "subagents"
    seen = rec.setdefault("helpers", {})
    started = rec.get("starting_at")
    found, prompt = [], None
    for path in sorted(files.glob(folder, "agent-*.jsonl")):
        agent = path.name[len("agent-"):-len(".jsonl")]
        entry = seen.get(agent, {})
        try:
            mtime = files.info(path).mtime
        except OSError:
            continue
        if entry.get("dead_named") or (entry.get("state") in FINAL and entry.get("mtime") == mtime):
            continue
        state = helper_state(files, folder, agent, started)
        entry = seen.setdefault(agent, {})
        entry.update(state=state["state"], mtime=mtime)
        if state["state"] != "dead":
            continue
        entry["dead_named"] = True
        if prompt is None:
            prompt = first_prompt(files, transcript, started)
        if state["stopped"] or agent in prompt:
            continue
        top = _top(files, folder, agent)
        found.append({"id": agent, "description": helper_meta(files, folder, agent).get("description", ""),
                      "folder": str(folder), "last_at": state["last_at"], "last_what": state["last_what"], "top": top,
                      "top_description": helper_meta(files, folder, top).get("description", "")})
    return found
