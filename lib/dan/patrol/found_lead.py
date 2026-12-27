from pathlib import Path

from dan.policy.read_budget import ReadBudget
from dan.policy.read_deferred import ReadDeferred
from dan.team.helper_state import helper_state


def found_lead(files, folder: Path, agent: str, started_at, meta: dict, reads: dict | None,
               answers: dict, leads: dict | None) -> dict | None:
    """Prefer this round's judgment even if the folder changed between ticks; an answer from records that could not
    be read (helper_state's unread) is kept for the round only, never across rounds."""
    key = folder, agent
    if leads is not None and key in leads:
        return leads[key]
    answer = answers.get(agent)
    if answer is None:
        try:
            with ReadBudget.judgment(reads):
                state = helper_state(files, folder, agent, started_at, reads=reads)
        except ReadDeferred:
            return None
        answer = {**state, "id": agent, "description": meta.get("description", "")}
        if not state.get("unread"):
            answers[agent] = answer
    if leads is not None:
        leads[key] = answer
    return answer
