from types import SimpleNamespace

import pytest

from dan.fakes.feature_graph import MemoryFeatureGraph


@pytest.fixture
def feature_graph():
    graph = MemoryFeatureGraph()
    return SimpleNamespace(
        port=graph,
        withdraw=graph.seed_withdrawn,
        seed_evidence=graph.seed_evidence,
        evidence=graph.read_evidence,
        partial_read=graph.seed_partial_read,
    )
