import json
from contextlib import contextmanager, nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.landing.absent_parent import AbsentParent
from dan.landing.bad_dependency import BadDependency
from dan.landing.feature_cleanup_pending import FeatureCleanupPending
from dan.landing.feature_store import FeatureStore
from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.local_features import LocalFeatures
from dan.landing.main.cli import main
from dan.testing.landing_folders import folder_case, memory


def feature():
    features = folder_case().features
    features.cut("P")
    features.cut("Q")
    features.cut("other", parent="Q", group="web")
    features.cut("A", parent="P", group="web")
    features.cut("B", parent="P", group="app", depends_on=("A",))
    return features


@pytest.mark.parametrize(
    "id,parent,group,depends_on,error",
    [("B", "P", "app", ("A",), BadDependency), ("P", None, None, (), BadDependency),
     ("b", "P", "app", (), BadDependency), ("b", "Q", "app", (), BadDependency),
     ("C", "missing", "app", (), AbsentParent), ("C", "P", "app", ("missing",), BadDependency),
     ("C", "P", "app", ("other",), BadDependency)],
    ids=["child-again", "parent-again", "casefold-sibling", "casefold-other-parent",
         "absent-parent", "unknown-sibling", "other-parents-child"],
)
def test_refused_cut_changes_nothing(id, parent, group, depends_on, error):
    features = feature()
    before = features.feature("P")
    with pytest.raises(error):
        features.cut(id, parent=parent, group=group, depends_on=depends_on)
    assert features.feature("P") == before


@pytest.mark.parametrize("state,dependencies,refused", [
    ("closed", [], True), ("withdrawn", [], True),
    ("closed", ["A"], False), ("withdrawn", ["A"], False),
], ids=["closed-fresh", "withdrawn-fresh", "closed-existing", "withdrawn-existing"])
def test_add_dependency_to_a_finished_child(state, dependencies, refused):
    ports = folder_case()
    ports.files.write_text("/features.json", json.dumps({"parents": ["P"], "children": {
        "A": {"parent": "P", "group": "web", "state": "open", "dependencies": []},
        "B": {"parent": "P", "group": "app", "state": state, "dependencies": dependencies},
    }}))
    before = ports.features.feature("P")
    if refused:
        with pytest.raises(BadDependency):
            ports.features.add_dependency("B", depends_on="A", at="t1", actor="lead")
    else:
        ports.features.add_dependency("B", depends_on="A", at="t1", actor="lead")
    assert ports.features.feature("P") == before


@pytest.mark.parametrize(
    "a,b,dependencies,ready,unmet",
    [("closed", "withdrawn", ["A"], True, ()), ("withdrawn", "closed", [], True, ()),
     ("withdrawn", "closed", ["A"], False, ("A",)), ("withdrawn", "withdrawn", [], False, ())],
    ids=["withdrawn-consumer", "withdrawn-independent", "withdrawn-producer", "all-withdrawn"],
)
def test_withdrawn_child(a, b, dependencies, ready, unmet):
    ports = folder_case()
    ports.files.write_text("/features.json", json.dumps({"parents": ["P"], "children": {
        "A": {"parent": "P", "group": "web", "state": a, "dependencies": []},
        "B": {"parent": "P", "group": "app", "state": b, "dependencies": dependencies},
    }}))
    found = ports.features.feature("P")
    assert [(child.id, child.state) for child in found.children] == [("A", a), ("B", b)]
    assert found.children[1].unmet_dependencies == unmet
    assert found.parent_ready is ready
    ports.features.close("A")
    assert ports.features.feature("P").children[0].state == a


def test_close_and_cleanup():
    features = feature()
    features.close("A")
    features.close("B", clean_failed="unsaved changes")
    assert features.cleanup_pending() == (FeatureCleanupPending("B", "app", "unsaved changes"),)
    assert features.feature("P").parent_ready
    features.cleanup_resolved("B", at="t1", actor="lead")
    features.cleanup_resolved("B", at="t2", actor="lead")
    assert features.cleanup_pending() == ()


@pytest.mark.parametrize(
    "revision,revision_of,current",
    [("b1", {"A": "a1"}, True), ("b2", {"A": "a1"}, False), ("b1", {"A": "a2"}, False), ("b1", {}, False)],
    ids=["same-inputs", "child-moved", "producer-moved", "producer-not-named"],
)
def test_evaluate(revision, revision_of, current):
    results = folder_case().feature_results
    results.result("B", "b1", {"A": "a1"})
    assert results.evaluate("B", revision, revision_of) is current


def test_change_keeps_a_writer_that_held_the_lock_first():
    ports = folder_case()
    ports.features.cut("P")

    @contextmanager
    def after_another_cut(path):
        ports.features.cut("C", parent="P", group="web")
        with ports.file_lock(path):
            yield

    late = LocalFeatures(FeatureStore(ports.files, Path("/features.json"), after_another_cut))
    late.cut("A", parent="P", group="web")
    assert [child.id for child in ports.features.feature("P").children] == ["A", "C"]


@pytest.mark.parametrize("error,code", [(BadDependency, 3), (AbsentParent, 4), (FeatureStoreFault, 5)])
def test_main_exits_with_the_feature_code(capsys, error, code):
    ports = memory()
    ports.manifest_scope = nullcontext
    command = Mock(side_effect=error("feature refusal"))
    ports.dispatch = lambda: (lambda manifest, create: object(), {"zone-push": command})
    with pytest.raises(SystemExit) as refused:
        main(lambda: ports, ["team.toml", "zone-push", "app"])
    assert refused.value.code == code
    assert "feature refusal" in capsys.readouterr().err
