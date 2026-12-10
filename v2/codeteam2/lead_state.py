"""lead_state: a work order's lead as a helper of its lane coordinator's session, in the state its records show
(SPEC-api-retry-wait-2026-12-02 §4.4, §4.6); at_work: whether that lead counts as at work.
"""
from collections.abc import Callable
from pathlib import Path

from .helpers._prompts_name import _prompts_name
from .helpers.helper_meta import helper_meta
from .helpers.helper_state import helper_state

ALIVE = ("blocked", "retry wait", "quiet")  # lead states that count as a running lead (§4.4: not shown ended)


def at_work(lead: dict | None, fallback: Callable[[], bool]) -> bool:
    """A found lead (lead_state's answer) is at work when its state is ALIVE; with no lead found, fallback() judges."""
    return lead["state"] in ALIVE if lead is not None else fallback()


def lead_state(rec: dict, trees, ids=()) -> dict | None:
    """The lead of the work-order folders `trees`, or of a ledger row whose tree tokens are `ids`: among the session's
    helpers, one an `agent-<id>` token in ids names, or one of the session's own (meta with no parentAgentId) whose
    first prompt, a later prompt or a SendMessage resume names one of the trees' paths at a name boundary, so a
    longer folder name that starts with a tree's path does not count (_prompts_name); the most recently written match
    wins. Its helper_state with `id` and `description` added; None when none is found, and
    when rec has no transcript or neither trees nor ids are given. `rec` is the session's loop record (transcript,
    starting_at)."""
    transcript = rec.get("transcript")
    if not transcript or not (trees or ids):
        return None
    folder = Path(transcript).with_suffix("") / "subagents"
    names = [str(tree) for tree in trees]
    named = {token.removeprefix("agent-") for token in (i.strip() for i in ids)
             if token.startswith("agent-") and "/" not in token}
    for _, agent in sorted(_written(folder), reverse=True):
        meta = helper_meta(folder, agent)
        if agent in named or not meta.get("parentAgentId") and _prompts_name(folder / f"agent-{agent}.jsonl", names):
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
