"""Land's stand-in for FeatureResults over one FeatureStore."""
from dan.landing.feature_results import FeatureResults
from dan.landing.feature_store import FeatureStore


class LocalFeatureResults(FeatureResults):
    def __init__(self, store: FeatureStore) -> None:
        self._store = store

    def result(self, child: str, revision: str, revision_of: dict[str, str]) -> None:
        with self._store.change({}) as results:
            results[child] = [revision, revision_of]

    def evaluate(self, child: str, revision: str, revision_of: dict[str, str]) -> bool:
        return self._store.read({}).get(child) == [revision, revision_of]
