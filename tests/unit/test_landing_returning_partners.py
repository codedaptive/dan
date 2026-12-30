from collections import namedtuple
from types import SimpleNamespace

import pytest

from dan.landing.landing.returning_partners import returning_partners
from dan.testing.landing_queue import feature_children
from tests.unit.landing_cases import landing_case


@pytest.mark.parametrize(
    "failed,expected",
    [("a", {"b": ["a"], "d": ["b"]}), ("b", {"d": ["b"]}), ("c", {})],
    ids=["producer", "middle", "independent"],
)
def test_returning_partners_takes_feature_consumers(landing_case, failed, expected):
    ports, team = landing_case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.update_ref(repo, "refs/heads/main", git.commit(repo, "base", allow_empty=True))
    view = namedtuple("FeatureView", "ok parent children parent_ready")
    ports.features = SimpleNamespace(feature=lambda parent: view(True, parent, feature_children(), True))
    members = [{"change_id": name, "zone": name.upper(), "commit": name} for name in "abcd"]
    carried = {name: {f"wo-{name}": "feature-p"} for name in "abcd"}

    assert returning_partners(ports, team, members, {failed}, carried) == expected
