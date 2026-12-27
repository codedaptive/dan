"""lead_state: a work order's lead as a helper of its lane coordinator's session, in the state its records show
(SPEC-api-retry-wait-2026-12-02 §4.4, §4.6); at_work: whether that lead counts as at work.
"""
from collections.abc import Callable
from pathlib import Path

from dan.model.patrol import PATROL_DEAD_MIN
from dan.policy.ledger import lead_ids
from dan.policy.read_budget import ReadBudget
from dan.policy.read_deferred import ReadDeferred
from dan.team.entries import directory, entries
from dan.team.helper_meta import helper_meta
from dan.team.helper_prompts import helper_prompts
from dan.team.prompts_name import prompts_name

from .folder_leads import folder_leads
from .found_lead import found_lead

ALIVE = ("blocked", "retry wait", "quiet")
ROUND_LEADS = "patrol_leads"


def at_work(lead: dict | None, fallback: Callable[[], bool]) -> bool:
    """A found lead (lead_state's answer) is at work when its state is ALIVE; with no lead found, fallback() judges."""
    return lead["state"] in ALIVE if lead is not None else fallback()


def lead_state(files, rec: dict, trees, ids=(), reads=None) -> dict | None:
    """The lead of the work-order folders `trees`, or of a ledger row whose tree tokens are `ids`: among the session's
    helpers, one an `agent-<id>` token in ids names, or one of the session's own (meta with no parentAgentId) whose
    first prompt, a later prompt or a SendMessage resume names one of the trees' paths at a name boundary, so a
    longer folder name that starts with a tree's path does not count (prompts_name); the most recently written match
    wins. Return its helper_state with `id` and `description`, or None without a match or when its state read
    is deferred. `reads` keeps prompt texts, offsets and unfinished lines across calls, and completed judgments
    while the helpers, session transcript and starting time are unchanged. None keeps nothing."""
    transcript = rec.get("transcript")
    if not transcript or not (trees or ids):
        return None
    folder = Path(transcript).with_suffix("") / "subagents"
    names = [str(tree) for tree in trees]
    named = set(lead_ids(ids))
    written = sorted(_written(files, folder), reverse=True)
    kept = _folder_prompts(reads, folder, written)
    started_at = rec.get("starting_at")
    metadata, answers = folder_leads(files, folder, written, started_at, reads)
    for _, agent, signature in written:
        if agent not in metadata:
            metadata[agent] = helper_meta(files, folder, agent)
        meta = metadata[agent]
        if agent in named or not meta.get("parentAgentId") and _matches(
                files, folder, agent, signature, names, kept, reads):
            return found_lead(files, folder, agent, started_at, meta, reads, answers,
                              reads.get(ROUND_LEADS) if reads is not None else None)
    return None


def _folder_prompts(reads: dict | None, folder: Path, written: list) -> dict:
    """Keep prompt entries only for helpers still present in this folder."""
    if reads is None:
        return {}
    key = ("prompt_texts", folder)
    previous = reads.get(key, {})
    reads[key] = {agent: previous[agent] for _, agent, _ in written if agent in previous}
    return reads[key]


def _matches(files, folder: Path, agent: str, signature: tuple[int, int], names: list[str], kept: dict, reads) -> bool:
    """Carry partial lines across grants and match only once the scan reaches the observed size."""
    if not names:
        return False
    seen, offset, rest, texts = kept.get(agent, (None, 0, b"", []))
    if seen == signature:
        return prompts_name(texts, names)
    size, _ = signature
    if size <= offset:
        offset, rest, texts = 0, b"", []
    grant = ReadBudget.grant(reads, size - offset)
    if grant:
        path = folder / f"agent-{agent}.jsonl"
        result = helper_prompts(files, path, offset, grant, rest)
        if result is None:
            try:
                ReadBudget.fail(reads, ("prompts", path), signature)
            except ReadDeferred:
                return False
            kept[agent] = None, offset, rest, texts
            return False
        ReadBudget.read_ok(reads, ("prompts", path))
        offset, rest, added = result
        texts.extend(added)
    complete = offset == size
    kept[agent] = signature if complete else None, offset, rest, texts
    return complete and prompts_name(texts, names)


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
