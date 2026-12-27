"""lead_state: a work order's lead as a helper of its lane coordinator's session, in the state its records show
(SPEC-api-retry-wait-2026-12-02 §4.4, §4.6); at_work: whether that lead counts as at work.
"""
from collections.abc import Callable
from pathlib import Path

from dan.model.patrol import PATROL_DEAD_MIN
from dan.policy.changed_transcripts import changed_transcripts
from dan.policy.ledger import lead_ids
from dan.team.entries import directory, entries
from dan.team.helper_meta import helper_meta
from dan.team.helper_state import helper_state
from dan.team.prompts_name import prompts_name

ALIVE = ("blocked", "retry wait", "quiet")  # lead states that count as a running lead (§4.4: not shown ended)


def at_work(lead: dict | None, fallback: Callable[[], bool]) -> bool:
    """A found lead (lead_state's answer) is at work when its state is ALIVE; with no lead found, fallback() judges."""
    return lead["state"] in ALIVE if lead is not None else fallback()


def lead_state(files, rec: dict, trees, ids=(), reads=None) -> dict | None:
    """The lead of the work-order folders `trees`, or of a ledger row whose tree tokens are `ids`: among the session's
    helpers, one an `agent-<id>` token in ids names, or one of the session's own (meta with no parentAgentId) whose
    first prompt, a later prompt or a SendMessage resume names one of the trees' paths at a name boundary, so a
    longer folder name that starts with a tree's path does not count (prompts_name); the most recently written match
    wins. Its helper_state with `id` and `description` added; None when none is found, and
    when rec has no transcript or neither trees nor ids are given. `rec` is the session's loop record (transcript,
    starting_at). `reads` is a dict the caller keeps between calls, so a helper transcript whose size and mtime have not
    changed is not searched for the same names again; None keeps nothing."""
    transcript = rec.get("transcript")
    if not transcript or not (trees or ids):
        return None
    folder = Path(transcript).with_suffix("") / "subagents"
    names = [str(tree) for tree in trees]
    named = set(lead_ids(ids))
    written = sorted(_written(files, folder), reverse=True)
    prompted = _prompted(files, folder, {agent: signature for _, agent, signature in written}, names,
                         {} if reads is None else reads)
    for _, agent, _ in written:
        meta = helper_meta(files, folder, agent)
        if agent in named or not meta.get("parentAgentId") and prompted(agent):
            return {**helper_state(files, folder, agent, rec.get("starting_at")), "id": agent,
                    "description": meta.get("description", "")}
    return None


def _prompted(files, folder: Path, stats: dict, names: list[str], reads: dict) -> Callable[[str], bool]:
    """prompted(agent): whether a prompt of the helper names one of names (prompts_name). stats: each helper's signature.
    The answers are kept in reads per folder and names, and one is used again while its helper's signature is the
    same. A helper not asked about, or whose transcript cannot be read, keeps no answer, so it is read when next asked."""
    key = ("prompts", folder, tuple(names))
    seen, answers = reads.get(key, ({}, {}))
    to_read, stats = changed_transcripts(stats, seen)
    kept = stats.keys() - set(to_read)
    seen, answers = {agent: stats[agent] for agent in kept}, {agent: answers[agent] for agent in kept}
    reads[key] = seen, answers

    def prompted(agent: str) -> bool:
        if agent not in answers:
            answer = prompts_name(files, folder / f"agent-{agent}.jsonl", names)
            if answer is None:
                return False
            seen[agent], answers[agent] = stats[agent], answer
        return answers[agent]

    return prompted


def _written(files, folder: Path) -> list[tuple[float, str, tuple[int, int]]]:
    """(mtime, id, signature) of each helper transcript in the folder, its signature being (size, mtime_ns); one gone
    between the listing and its stat is left out."""
    out = []
    for path in entries(files, folder, "agent-*.jsonl"):
        try:
            info = files.info(path)
            out.append((info.mtime, path.name[len("agent-"):-len(".jsonl")], (info.size, info.mtime_ns)))
        except OSError:
            continue
    return out


def open_work_order_leads(ports, t, lane, records, skip, now, rec, reads=None) -> list[str]:
    """The "wo" names of lane's open work-order records (work_order_records) whose lead is at work. A tree whose lead
    lead_state finds (rec: the lane's session record) counts only when that lead is blocked, in the retry wait or
    quiet; a dead or handed-back lead never counts, whoever is inside its tree or however recent its activity. When
    no lead is found the tree is measured: someone inside (ports.ledger.someone_inside), or activity within
    PATROL_DEAD_MIN. Left out: other lanes' records (before any tree is judged), queued or held ones, a missing
    tree, a tree in skip (resolved paths a ledger row already judges or waits on), and one the landing tool holds
    (ports.ledger.landing_holds). The landing tool's own docs- and revert-orders count like any other. A tree named by two
    records counts once. t: v1's team; reads: lead_state's."""
    out, seen = [], set(skip)
    for wo in records:
        if wo["zone"] != lane or wo.get("queued") or wo.get("held"):
            continue
        tree = Path(wo["tree"])
        if not directory(ports.files, tree) or ports.files.resolve(tree) in seen or ports.ledger.landing_holds(t, tree):
            continue
        if at_work(lead_state(ports.files, rec, [tree], reads=reads), lambda: (
                ports.ledger.someone_inside(tree) or now - ports.ledger.last_activity(tree) < PATROL_DEAD_MIN * 60)):
            seen.add(ports.files.resolve(tree))
            out.append(wo["wo"])
    return out
