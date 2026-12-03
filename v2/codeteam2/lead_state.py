"""lead_state: a work order's lead as a helper of its lane coordinator's session, in the state its records show
(SPEC-api-retry-wait-2026-12-02 §4.4, §4.6); at_work: whether that lead counts as at work.
"""
from collections.abc import Callable
from pathlib import Path

from .helpers._first_prompt import _first_prompt
from .helpers.helper_meta import helper_meta
from .helpers.helper_state import helper_state

ALIVE = ("blocked", "retry wait", "quiet")  # lead states that count as a running lead (§4.4: not shown ended)


def at_work(lead: dict | None, fallback: Callable[[], bool]) -> bool:
    """A found lead (lead_state's answer) is at work when its state is ALIVE; with no lead found, fallback() judges."""
    return lead["state"] in ALIVE if lead is not None else fallback()


def lead_state(rec: dict, trees) -> dict | None:
    """The lead of the work-order folders `trees`: the session's own helper (meta with no parentAgentId) whose first
    prompt names one of the trees' paths, the most recently written one. Its helper_state with `id` and
    `description` added; None when none is found. `rec` is the session's loop record (transcript, starting_at)."""
    transcript = rec.get("transcript")
    if not transcript or not trees:
        return None
    folder = Path(transcript).with_suffix("") / "subagents"
    names = [str(tree) for tree in trees]
    for _, agent in sorted(_written(folder), reverse=True):
        meta = helper_meta(folder, agent)
        if meta.get("parentAgentId"):
            continue
        prompt = _first_prompt(folder / f"agent-{agent}.jsonl")
        if any(name in prompt for name in names):
            return {**helper_state(folder, agent, rec.get("starting_at")), "id": agent,
                    "description": meta.get("description", "")}
    return None


def _written(folder: Path) -> list[tuple[float, str]]:
    """(mtime, id) of each helper transcript in the folder; one gone between the listing and its stat is left out."""
    out = []
    for path in folder.glob("agent-*.jsonl"):
        try:
            out.append((path.stat().st_mtime, path.name[len("agent-"):-len(".jsonl")]))
        except OSError:
            continue
    return out
