from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
from hashlib import sha256

from dan.landing.features.close_child import close_child
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.finish_zone_order import finish_zone_order
from dan.landing.folders.holds_more import holds_more
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.kept_on_failure import kept_on_failure
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.request_branch_tip import request_branch_tip
from dan.landing.moves.locks import file_lock
from dan.landing.shared.commands import now
from dan.landing.shared.records import open_records
from dan.model.errors import JjError
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _revision(saved: object) -> str | None:
    value = saved.get("revision") if isinstance(saved, dict) else None
    return value if isinstance(value, str) and value.strip() else None


@dataclass
class ZoneOrderClose:
    ports: LandingPorts
    team: Team
    zone: str
    refusal: SystemExit | None = None

    @contextmanager
    def independent(self) -> Iterator[None]:
        try:
            yield
        except SystemExit as error:
            if error.code != 3 or getattr(error, "rule", None) not in ("proof-mismatch", "proof-unavailable"):
                raise
            self.refusal = self.refusal or error

    @contextmanager
    def resume(self, *, already: bool = False) -> Iterator[set[str]]:
        yield set() if already else self._resume_pending()
        if self.refusal:
            raise self.refusal

    def _resume_pending(self) -> set[str]:
        covered, unknown = set(), None
        for _, candidate in open_records(self.ports, self.team):
            if candidate.get("zone") != self.zone or "verified_close" not in candidate:
                continue
            wo = candidate["wo"]
            revision = _revision(candidate["verified_close"])
            with self.independent(), self.locked(wo) as rec:
                saved = rec.get("verified_close")
                revision = _revision(saved)
                state = self.state(wo, replay=True)
                match state, saved:
                    case ("withdrawn", _) | ("closed", {"kind": "kept"}):
                        continue
                if revision:
                    self._resume_order(rec, saved, state)
            if revision:
                covered.add(revision)
                continue
            with self.independent():
                refuse_feature(self.ports, f"proof-unavailable {wo}: saved revision", "proof-unavailable")
            unknown = self.refusal
        if unknown:
            raise unknown
        return covered

    def _resume_order(self, rec: dict, saved: dict, state: str) -> None:
        ids = saved.get("ids")
        run = partial(finish_zone_order, self.ports, self.team, rec, zone=self.zone, revision=saved["revision"],
                      zone_test_id=ids[0] if isinstance(ids, list) and ids else None, state=state,
                      ref=saved.get("ref"), sha=saved.get("sha"), remove=partial(remove_request_tree, self.ports, self.team, rec))
        self.finish(rec, saved["revision"], run)

    @contextmanager
    def locked(self, wo: str) -> Iterator[dict]:
        if not getattr(self.ports, "promotion_store", None):
            refuse_feature(self.ports, f"proof-unavailable {wo}: order store", "proof-unavailable")
        store = self.ports.files.resolve(self.ports.promotion_store)
        self.ports.files.ensure_folder(store.parent)
        with file_lock(self.ports, store.parent / f"{store.name}.order-{sha256(wo.encode()).hexdigest()}.lock"):
            rec = self.team.wo(wo) if self.ports.files.exists(self.team.wo_file(wo)) else None
            if not rec or rec.get("zone") != self.zone or rec.get("wo") != wo:
                refuse_feature(self.ports, f"proof-unavailable {wo}: saved order", "proof-unavailable")
            yield rec

    def state(self, wo: str, *, replay: bool = False) -> str:
        try:
            state = self.ports.feature_policy.order_state(wo, store=self.ports.promotion_store)
        except (PolicyFault, AttributeError) as error:
            detail = getattr(error, "detail", "")
            refuse_feature(self.ports, f"proof-unavailable {wo}: order_state: {error} {detail}".rstrip(), "proof-unavailable")
        if state not in ("open", "closed", "withdrawn", "absent") or (replay and state == "absent"):
            refuse_feature(self.ports, f"proof-unavailable {wo}: order_state {state} in store", "proof-unavailable")
        return state

    @contextmanager
    def guard(self, rec: dict) -> Iterator[None]:
        wo = rec["wo"]
        with kept_on_failure(self.ports, partial(kept_line, wo)):
            try:
                yield
            except AttributeError as error:
                refuse_feature(self.ports, f"proof-unavailable {wo}: {error}", "proof-unavailable")
            except (PolicyFault, OSError, ImportError) as error:
                self.ports.emit(f"held {wo}: order not finished: {error} {getattr(error, 'detail', '')}".rstrip(),
                                file=self.ports.stderr())

    def finish(self, rec: dict, revision: str, run: Callable[[], str | None]) -> None:
        with self.guard(rec):
            self.contained_branch(rec, revision)
            if not run():
                self.ports.emit(f"held {rec['wo']}: order not finished at {revision}", file=self.ports.stderr())
                return
            self._finalize(rec)

    def _finalize(self, rec: dict) -> None:
        from dan.model.close_disposition import CloseDisposition
        saved = rec["verified_close"]
        payload = {k: v for k, v in (("error", saved.get("error")), ("kept", tuple(saved.get("kept", ())))) if v}
        close_child(self.ports, self.team, rec, disposition=CloseDisposition(saved["kind"], **payload))
        if saved["kind"] == "clean-failed":
            self.ports.emit(kept_line(rec["wo"], saved["error"]), file=self.ports.stderr())
        elif saved["kind"] == "removed":
            self.remove_request(rec, saved["revision"], landed=saved)

    def contained_branch(self, rec: dict, commit: str) -> str | None:
        branch, tip = request_branch_tip(self.ports, self.team, rec)
        if not tip:
            return None
        if not self.ports.git_history.merge_bases(str(self.team.repo), commit, tip, first=True) or holds_more(
                self.ports, self.team, rec, commit, tip):
            raise JjError(f"{branch} at {tip} holds commits {commit} does not")
        return branch

    def remove_request(self, rec: dict, commit: str, *, landed: dict | None = None) -> None:
        ports, team, wo = self.ports, self.team, rec["wo"]
        if landed is None:
            remove_request_tree(ports, team, rec)
        if branch := self.contained_branch(rec, commit):
            ports.git_history.delete_branch(str(team.repo), branch)
        if landed is not None:
            team.log({"time": now(ports), "landed": wo, "zone": self.zone, "commit": commit,
                      "ref": landed["ref"], "sha": landed["sha"], **({"done": rec["done"]} if "done" in rec else {})})
        ports.files.remove(team.dir / "checks" / f"{wo}.jsonl", missing_ok=True)
        ports.files.remove(team.wo_file(wo), missing_ok=True)
