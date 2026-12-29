import pytest

from dan.model.absent_parent import AbsentParent
from dan.model.bad_dependency import BadDependency
from dan.model.feature_cleanup_pending import FeatureCleanupPending
from dan.model.feature_view import FeatureView
from dan.model.feature_store_fault import FeatureStoreFault
from dan.ports.feature_graph import FeatureGraph


@pytest.mark.parametrize("child,dependencies,error,reason", [
    ("B", (), None, None), ("B", ("A",), None, None),
    ("B", ("missing",), BadDependency, None), ("B", ("other",), BadDependency, None),
    ("A", (), BadDependency, "record-exists"), ("a", (), BadDependency, "id-clash"),
])
def test_cut(feature_graph, child, dependencies, error, reason):
    graph: FeatureGraph = feature_graph.port
    assert graph.cut("P") is None
    assert graph.cut("Q") is None
    assert graph.cut("other", parent="Q", group="other-zone") is None
    assert graph.cut("A", parent="P", group="alpha") is None
    feature_graph.seed_evidence("A", ("existing-result",))
    before = graph.feature("P")
    if error:
        with pytest.raises(error) as caught:
            graph.cut(child, parent="P", group="beta", depends_on=dependencies)
        assert caught.value.exit_code == 3
        if reason:
            assert reason in str(caught.value)
        assert graph.feature("P") == before
        assert feature_graph.evidence("A") == ("existing-result",)
    else:
        assert graph.cut(child, parent="P", group="beta", depends_on=dependencies) is None
        view = graph.feature("P")
        assert view.parent == "P"
        assert [(c.id, c.group, c.state, c.dependencies, c.unmet_dependencies, c.cleanup_pending)
                for c in view.children] == [
                    ("A", "alpha", "open", (), (), False),
                    ("B", "beta", "open", dependencies, dependencies, False),
                ]


@pytest.mark.parametrize("case,state,evidence", [
    ("add", "open", None), ("add", "open", "new-edge-evidence"),
    ("duplicate", "open", "new-edge-evidence"),
    ("duplicate", "closed", "new-edge-evidence"), ("duplicate", "withdrawn", "new-edge-evidence"),
    ("unknown", "open", None), ("other-parent", "open", None), ("cycle", "open", None),
    ("add", "closed", "new-edge-evidence"), ("add", "withdrawn", "new-edge-evidence"),
])
def test_add_dependency(feature_graph, case, state, evidence):
    graph: FeatureGraph = feature_graph.port
    graph.cut("P")
    graph.cut("Q")
    graph.cut("other", parent="Q", group="other-zone")
    graph.cut("A", parent="P", group="alpha")
    graph.cut("C", parent="P", group="gamma")
    graph.cut("B", parent="P", group="beta", depends_on=("A",))
    feature_graph.seed_evidence("B", ("existing-result",))
    if state == "closed":
        graph.close("B")
    elif state == "withdrawn":
        feature_graph.withdraw("B")
    before = graph.feature("P")
    if case in ("cycle", "unknown", "other-parent") or (case == "add" and state != "open"):
        consumer = "A" if case == "cycle" else "B"
        producer = {"cycle": "B", "unknown": "missing", "other-parent": "other"}.get(case, "C")
        with pytest.raises(BadDependency) as caught:
            graph.add_dependency(consumer, depends_on=producer, at="t1", actor="lead", evidence=evidence)
        assert caught.value.exit_code == 3
        if state != "open":
            assert "transition-not-allowed" in str(caught.value)
        if case == "cycle":
            assert "cycle:" in str(caught.value) and "A" in str(caught.value) and "B" in str(caught.value)
        assert graph.feature("P") == before
    else:
        producer = "A" if case == "duplicate" else "C"
        assert graph.add_dependency("B", depends_on=producer, at="t1", actor="lead", evidence=evidence) is None
        assert graph.add_dependency("B", depends_on=producer, at="t2", actor="lead", evidence=evidence) is None
        if case == "duplicate":
            assert graph.feature("P") == before
    children = {child.id: child for child in graph.feature("P").children}
    assert children["A"].dependencies == ()
    assert children["B"].state == state
    assert children["B"].group == "beta"
    assert set(children["B"].dependencies) == ({"A", "C"} if case == "add" and state == "open" else {"A"})
    assert len(children["B"].dependencies) == (2 if case == "add" and state == "open" else 1)
    assert feature_graph.evidence("B") == ("existing-result",)


@pytest.mark.parametrize("actions,expected,ready", [
    ((), (), False),
    (("A",), (("A", "alpha", "open", (), (), False),), False),
    (("B", "A", "close:A"), (("A", "alpha", "closed", (), (), False),
                            ("B", "beta", "open", (), (), False)), False),
    (("A", "B:A", "close:B"), (("A", "alpha", "open", (), (), False),
                              ("B", "beta", "closed", ("A",), ("A",), False)), False),
    (("A", "B:A", "close:A", "close:B"), (("A", "alpha", "closed", (), (), False),
                                         ("B", "beta", "closed", ("A",), (), False)), True),
    (("A", "withdraw:A"), (("A", "alpha", "withdrawn", (), (), False),), False),
    (("A", "B:A", "withdraw:A", "close:B"), (("A", "alpha", "withdrawn", (), (), False),
                                            ("B", "beta", "closed", ("A",), ("A",), False)), False),
    (("A", "B:A", "close:B", "withdraw:A"), (("A", "alpha", "withdrawn", (), (), False),
                                            ("B", "beta", "closed", ("A",), ("A",), False)), False),
    (("A", "B", "withdraw:A", "close:B"), (("A", "alpha", "withdrawn", (), (), False),
                                          ("B", "beta", "closed", (), (), False)), True),
])
def test_feature(feature_graph, actions, expected, ready):
    graph: FeatureGraph = feature_graph.port
    assert graph.cut("P") is None
    for action in actions:
        if action.startswith("close:"):
            assert graph.close(action[6:]) is None
        elif action.startswith("withdraw:"):
            feature_graph.withdraw(action[9:])
        else:
            child, _, producer = action.partition(":")
            assert graph.cut(child, parent="P", group={"A": "alpha", "B": "beta"}[child],
                             depends_on=(producer,) if producer else ()) is None
    view = graph.feature("P")
    assert isinstance(view, FeatureView)
    assert view.ok is True
    assert view.parent == "P"
    assert view.parent_ready is ready
    assert tuple((c.id, c.group, c.state, c.dependencies, c.unmet_dependencies, c.cleanup_pending)
                 for c in view.children) == expected


@pytest.mark.parametrize("case,error,code", [
    ("absent", AbsentParent, 4),
    ("partial", FeatureStoreFault, 5),
])
def test_feature_read_errors(feature_graph, case, error, code):
    graph: FeatureGraph = feature_graph.port
    if case == "partial":
        assert graph.cut("P") is None
        assert graph.cut("A", parent="P", group="alpha") is None
        feature_graph.partial_read("P")
    with pytest.raises(error) as caught:
        graph.feature("P")
    assert caught.value.exit_code == code


@pytest.mark.parametrize("failure,pending", [(None, False), ("remove failed", True)])
def test_close(feature_graph, failure, pending):
    graph: FeatureGraph = feature_graph.port
    assert graph.cut("P") is None
    assert graph.cut("A", parent="P", group="alpha") is None
    assert graph.close("A", clean_failed=failure) is None
    view = graph.feature("P")
    assert view.parent_ready is True
    assert view.children[0].state == "closed"
    assert view.children[0].cleanup_pending is pending


@pytest.mark.parametrize("failure,expected", [
    (None, ()),
    ("remove failed", (("A", "alpha", "remove failed"),)),
])
def test_cleanup_pending(feature_graph, failure, expected):
    graph: FeatureGraph = feature_graph.port
    assert graph.cut("P") is None
    assert graph.cut("A", parent="P", group="alpha") is None
    assert graph.close("A", clean_failed=failure) is None
    pending = graph.cleanup_pending()
    assert isinstance(pending, tuple)
    assert all(isinstance(row, FeatureCleanupPending) for row in pending)
    assert tuple((row.id, row.group, row.error) for row in pending) == expected


@pytest.mark.parametrize("evidence", [None, "cleanup-proof"])
def test_cleanup_resolved(feature_graph, evidence):
    graph: FeatureGraph = feature_graph.port
    assert graph.cut("P") is None
    assert graph.cut("A", parent="P", group="alpha") is None
    assert graph.close("A", clean_failed="remove failed") is None
    assert graph.cleanup_resolved("A", at="t1", actor="lead", evidence=evidence) is None
    assert graph.cleanup_resolved("A", at="t2", actor="lead", evidence=evidence) is None
    assert graph.cleanup_pending() == ()
    view = graph.feature("P")
    assert view.children[0].state == "closed"
    assert view.children[0].cleanup_pending is False
    assert view.parent_ready is True
