from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace

from dan.landing.features.current_children import current_children
from dan.landing.features.producer_side import producer_side
from dan.landing.moves.locks import file_lock
from dan.landing.shared.records import read_record, save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


class FeatureStore:
    """The features (SPEC v5.5 §17A step 9) in team.dir/v55-features.json, keyed by parent: {"parent", "children",
    "parent_ready"}, with land's own metadata of the parent under "dan". Each child is {"id", "parent", "group" (its
    zone), "state", "dependencies" (its producers), "unmet_dependencies", "cleanup_pending"}; joining and landing add
    "joined", "squash", "change_id" and "landed". A feature with a correction is marked "corrected"; read and edit give
    it "current", {superseded child: current attempt} from the feature policy, which is never saved."""

    def __init__(self, ports: LandingPorts, team: Team):
        self.ports, self.team = ports, team
        self.path = team.dir / "v55-features.json"

    def read(self, *, project: bool = True) -> dict:
        """The features as saved and, with project, each corrected one's "current" from the feature policy."""
        features = read_record(self.ports.files, self.path, {})
        if project:
            self._project(features)
        return features

    def _project(self, features: dict) -> None:
        for parent, feature in features.items():
            if not feature.get("corrected"):
                continue
            view = self.ports.feature_policy.feature(parent, store=self.ports.promotion_store)
            local = {child["id"] for child in feature["children"]}
            if any(child.id not in local for child in view.children):
                view = replace(view, children=tuple(child for child in view.children if child.id in local))
            feature["current"] = {
                child.id: current for child in view.children
                if (current := view.current_attempt(child.id)) in local and current != child.id}

    @contextmanager
    def edit(self) -> Iterator[dict]:
        """The features to change in place, saved whole on a normal exit with each unmet_dependencies and parent_ready
        worked out again; features left as they were are not written. The lock is not re-entrant, and no other lock is
        taken inside it."""
        with file_lock(self.ports, self.team.dir / "v55-features.lock"):
            features = read_record(self.ports.files, self.path, {})
            before = deepcopy(features)
            self._project(features)
            yield features
            self._project(features)
            for feature in features.values():
                _derive(feature)
                feature.pop("current", None)
            if features != before:
                save_record(self.ports, self.path, features)

    def child(self, wo: str, features: dict | None = None) -> dict | None:
        """The child wo, from features when given (inside edit), else as saved."""
        features = self.read() if features is None else features
        children = (child for feature in features.values() for child in feature["children"])
        return next((child for child in children if child["id"] == wo), None)

    def sides(self, wo: str) -> dict[str, str]:
        """{producer: commit} of the direct producers of the child wo (producer_side). A withdrawn producer, and one
        with no commit to take, are left out."""
        found = {child["id"]: producer_side(self.ports, self.team, child) for child in self._producers(wo)}
        return {name: commit for name, commit in found.items() if commit}

    def partners(self, wo: str) -> list[str]:
        """The ZONE/REQUEST words of the direct producers of the child wo, withdrawn ones left out."""
        return [f"{child['group']}/{child['id']}" for child in self._producers(wo)]

    def _producers(self, wo: str) -> list[dict]:
        features = self.read()
        child = self.child(wo, features)
        if child is None:
            return []
        feature = features[child["parent"]]
        siblings = {sibling["id"]: sibling for sibling in feature["children"]}
        current = feature.get("current", {})
        names = dict.fromkeys(current.get(name, name) for name in child["dependencies"])
        return [siblings[name] for name in names if siblings[name]["state"] != "withdrawn"]


def _derive(feature: dict) -> None:
    states = {child["id"]: child["state"] for child in feature["children"]}
    current = feature.get("current", {})
    children = current_children(feature)
    for child in children:
        child["unmet_dependencies"] = [
            name for name in child["dependencies"] if states[current.get(name, name)] != "closed"]
    active = [child for child in children if child["state"] != "withdrawn"]
    feature["parent_ready"] = bool(active) and all(
        child["state"] == "closed" and not child["unmet_dependencies"] for child in active)
