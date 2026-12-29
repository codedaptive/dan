from collections.abc import Callable, Iterable
from dataclasses import asdict

from dan.model.correction_result import CorrectionResult
from dan.model.errors import RejectionHistoryError
from dan.model.files import FilePath
from dan.model.order_intent import OrderIntent
from dan.model.rejection import Rejection
from dan.model.rejection_entry import RejectionEntry


def _intent(state: dict) -> OrderIntent:
    return OrderIntent(**{**state["intent"], "dependencies": tuple(state["intent"]["dependencies"])})


def _rejections(state: dict) -> tuple[Rejection, ...]:
    return tuple(Rejection(**{**item, "evidence": tuple(item["evidence"])}) for item in state.get("rejections", ()))


def _entries(root: str, state: dict) -> dict[str, RejectionEntry]:
    if not state:
        return {}
    grouped: dict[str, list[Rejection]] = {}
    for item in _rejections(state):
        grouped.setdefault(item.submission_id, []).append(item)
    intent = _intent(state)
    outcomes = state.get("outcomes", {})
    authorizations = state.get("authorizations", {})
    consumed = state.get("consumed", {})
    return {submission_id: RejectionEntry(
        root, submission_id, intent, tuple(rejections),
        CorrectionResult(**outcomes[submission_id]) if submission_id in outcomes else None,
        tuple(authorizations[submission_id]) if submission_id in authorizations else None,
        consumed.get(submission_id))
        for submission_id, rejections in grouped.items()}


def _eligible(entry: RejectionEntry, successor: str | None) -> bool:
    if entry.outcome is None or entry.consumed_by not in (None, successor):
        return False
    return entry.outcome.disposition == "issue" or (
        entry.outcome.disposition == "refer" and entry.authorization is not None)


def _write_once(state: dict, field: str, submission_id: str, value: object, refusal: str) -> bool:
    saved = state.get(field, {}).get(submission_id)
    if saved is None:
        state.setdefault(field, {})[submission_id] = value
        return True
    if saved != value:
        raise RejectionHistoryError(refusal)
    return False


class RejectionRecords:
    """The history rules over one JSON-shaped state per root. A subclass stores the states:
    `_load` gives {} for an unknown root; `_update` saves when `change` returns True, without interleaving
    writers of a root; `_load_all` gives (root, state) pairs."""

    _load: Callable[[FilePath, str], dict]
    _update: Callable[[FilePath, str, Callable[[dict], bool]], bool]
    _load_all: Callable[[FilePath], Iterable[tuple[str, dict]]]

    def record(self, root: str, rejection: Rejection, *, intent: OrderIntent, team_root: FilePath) -> bool:
        def change(state: dict) -> bool:
            if state and _intent(state) != intent:
                raise RejectionHistoryError(f"{root}: conflicting order intent")
            for saved in _rejections(state):
                if (saved.order, saved.revision) == (rejection.order, rejection.revision):
                    if saved != rejection:
                        raise RejectionHistoryError(
                            f"{root}: conflicting rejection of {rejection.order} at {rejection.revision}")
                    return False
            state.setdefault("intent", asdict(intent))
            state.setdefault("rejections", []).append(asdict(rejection))
            return True

        return self._update(team_root, root, change)

    def history(self, root: str, *, team_root: FilePath) -> tuple[Rejection, ...]:
        return _rejections(self._load(team_root, root))

    def record_outcome(self, root: str, submission_id: str, result: CorrectionResult, *,
                       team_root: FilePath) -> bool:
        def change(state: dict) -> bool:
            if submission_id not in _entries(root, state):
                raise RejectionHistoryError(f"{root}/{submission_id}: no recorded rejection")
            return _write_once(state, "outcomes", submission_id, asdict(result),
                               f"{root}/{submission_id}: conflicting outcome")

        return self._update(team_root, root, change)

    def authorize(self, root: str, submission_id: str, *, by: str, at: str, team_root: FilePath) -> bool:
        def change(state: dict) -> bool:
            if state.get("outcomes", {}).get(submission_id, {}).get("disposition") != "refer":
                raise RejectionHistoryError(f"{root}/{submission_id}: only a refer outcome can be authorized")
            return _write_once(state, "authorizations", submission_id, [by, at],
                               f"{root}/{submission_id}: conflicting authorization")

        return self._update(team_root, root, change)

    def consume(self, root: str, submission_id: str, *, successor: str, team_root: FilePath) -> bool:
        def change(state: dict) -> bool:
            entry = _entries(root, state).get(submission_id)
            if entry is None or not _eligible(entry, successor):
                raise RejectionHistoryError(f"{root}/{submission_id}: cannot be consumed by {successor}")
            if entry.consumed_by == successor:
                return False
            state.setdefault("consumed", {})[submission_id] = successor
            return True

        return self._update(team_root, root, change)

    def entry(self, root: str, submission_id: str, *, team_root: FilePath) -> RejectionEntry | None:
        return _entries(root, self._load(team_root, root)).get(submission_id)

    def entry_for_order(self, order: str, *, team_root: FilePath,
                        successor: str | None = None) -> RejectionEntry:
        entries = [entry
                   for root, state in self._load_all(team_root)
                   for entry in _entries(root, state).values()
                   if any(item.order == order for item in entry.rejections)]
        matches = [entry for entry in entries if _eligible(entry, successor)]
        if len(matches) == 1:
            return matches[0]
        named = ", ".join(f"{entry.root}/{entry.submission_id}" for entry in matches or entries)
        raise RejectionHistoryError(f"order {order}: {len(matches)} eligible rejections ({named or 'none recorded'})")
