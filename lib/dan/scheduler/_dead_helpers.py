"""_dead_helpers: the helpers of a session that their records show dead and the session has not been told of
(SPEC-api-retry-wait-2026-12-02 §4.5)."""
from pathlib import Path

from dan.policy.read_budget import ReadBudget
from dan.policy.read_deferred import ReadDeferred
from dan.team.first_prompt import first_prompt
from dan.team.helper_meta import helper_meta
from dan.team.helper_state import TAIL, helper_state

from .waiting_helpers import _top

FINAL = ("handed back", "dead")
UNKNOWN_STOP_S = 1800


def _tail_size(files, path):
    try:
        return min(files.info(path).size, TAIL)
    except OSError:
        return 0


def _candidates(files, folder, seen, done):
    for path in sorted(files.glob(folder, "agent-*.jsonl")):
        agent = path.stem.removeprefix("agent-")
        entry = seen.get(agent, {})
        try:
            info = files.info(path)
        except OSError:
            continue
        if entry.get("dead_named") or (entry.get("state") in FINAL and entry.get("mtime") == info.mtime):
            continue
        if done.get(agent) != (info.size, info.mtime_ns):
            yield agent, info


def _judgments(files, folder, transcript, started, candidates, reads):
    stops, prompt = {}, None
    for agent, info in candidates:
        try:
            with ReadBudget.judgment(reads):
                state = helper_state(files, folder, agent, started, stops=stops, reads=reads)
                if state["state"] == "dead" and state["stopped"] is not None and prompt is None:
                    ReadBudget.require(reads, _tail_size(files, transcript))
                    prompt = first_prompt(files, transcript, started)
        except ReadDeferred:
            continue
        yield agent, info, state, prompt


def _ready(entry, state, now):
    if state["stopped"] is not None:
        entry.pop("unknown_at", None)
        return True
    if state["state"] != "dead":
        return False
    return now - entry.setdefault("unknown_at", now) >= UNKNOWN_STOP_S and not entry.get("unknown_sent")


def _dead_item(files, folder, agent, state):
    top = _top(files, folder, agent)
    return {"id": agent, "description": helper_meta(files, folder, agent).get("description", ""),
            "folder": str(folder), "last_at": state["last_at"], "last_what": state["last_what"], "top": top,
            "top_description": helper_meta(files, folder, top).get("description", "")}


def _dead_helpers(files, rec: dict, transcript, *, now: float, reads=None) -> list[dict]:
    """Mark newly dead helpers, skipping those stopped or named in the session's first prompt.
    Leave deferred entries untouched and carry completed judgments until this pass finishes. A helper whose stop
    is unknown is left unjudged until a readable pass decides it or until UNKNOWN_STOP_S after the first pass
    that found it so, when it is reported once marked unknown_stop."""
    transcript = Path(transcript)
    folder = transcript.with_suffix("") / "subagents"
    seen = rec.setdefault("helpers", {})
    started = rec.get("starting_at")
    reads = {} if reads is None else reads
    done = reads.pop(("dead", folder, started), {})
    before = ReadBudget.deferred(reads)
    found = []
    candidates = _candidates(files, folder, seen, done)
    for agent, info, state, prompt in _judgments(files, folder, transcript, started, candidates, reads):
        entry = seen.setdefault(agent, {})
        if not _ready(entry, state, now):
            continue
        done[agent] = (info.size, info.mtime_ns)
        entry.update(state=state["state"], mtime=info.mtime)
        if state["state"] != "dead":
            continue
        entry["dead_named"] = True
        if state["stopped"] is None:
            entry["unknown_sent"] = True
            found.append({**_dead_item(files, folder, agent, state), "unknown_stop": True})
        elif not state["stopped"] and agent not in prompt:
            found.append(_dead_item(files, folder, agent, state))
    if ReadBudget.deferred(reads) > before:
        reads["dead", folder, started] = done
    return found
