import json
from contextlib import contextmanager, nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.landing.cleanup_pending import CleanupPending
from dan.landing.feature_error import FeatureError
from dan.landing.local_features import LocalFeatures
from dan.landing.main.cli import main
from dan.testing.landing_folders import folder_case, memory


def feature():
    features = folder_case().features
    features.cut("A", "P", "web", ())
    features.cut("B", "P", "app", ("A",))
    return features


@pytest.mark.parametrize(
    "revision,revision_of,current",
    [("b1", {"A": "a1"}, True), ("b2", {"A": "a1"}, False), ("b1", {"A": "a2"}, False), ("b1", {}, False)],
    ids=["same-inputs", "child-moved", "producer-moved", "producer-not-named"],
)
def test_evaluate(revision, revision_of, current):
    features = feature()
    features.result("B", "b1", {"A": "a1"})
    assert features.evaluate("B", revision, revision_of) is current


@pytest.mark.parametrize(
    "closed,parent,group,dependencies,refused",
    [(False, "P", "app", ("A",), False), (False, "P", "app", (), False), (True, "P", "app", ("A",), True),
     (False, "Q", "app", (), True), (False, "P", "web", ("A",), True), (False, "P", "app", ("A", "C"), True)],
    ids=["same", "fewer-producers", "closed", "other-parent", "other-group", "new-producer"],
)
def test_repeated_cut_keeps_evidence(closed, parent, group, dependencies, refused):
    features = feature()
    features.cut("C", "P", "web", ())
    features.result("B", "b1", {"A": "a1"})
    if closed:
        features.close("B")
    before = features.feature("P")
    with pytest.raises(FeatureError) if refused else nullcontext() as error:
        features.cut("B", parent, group, dependencies)
    if refused:
        assert error.value.code == 3
    assert features.feature("P") == before
    assert features.evaluate("B", "b1", {"A": "a1"})


@pytest.mark.parametrize(
    "a,b,dependencies,ready,unmet",
    [("closed", "withdrawn", ["A"], True, ()), ("withdrawn", "closed", [], True, ()),
     ("withdrawn", "closed", ["A"], False, ("A",)), ("withdrawn", "withdrawn", [], False, ())],
    ids=["withdrawn-consumer", "withdrawn-independent", "withdrawn-producer", "all-withdrawn"],
)
def test_withdrawn_child(a, b, dependencies, ready, unmet):
    ports = folder_case()
    ports.files.write_text("/features.json", json.dumps({
        "A": {"parent": "P", "group": "web", "state": a, "dependencies": []},
        "B": {"parent": "P", "group": "app", "state": b, "dependencies": dependencies},
    }))
    found = ports.features.feature("P")
    assert [(child.id, child.state) for child in found.children] == [("A", a), ("B", b)]
    assert found.children[1].unmet_dependencies == unmet
    assert found.parent_ready is ready
    ports.features.close("A")
    assert ports.features.feature("P").children[0].state == a


def test_close_and_cleanup():
    features = feature()
    features.close("ORDINARY", clean_failed="kept")
    features.close("A")
    features.close("B", clean_failed="unsaved changes")
    assert features.cleanup_pending() == (CleanupPending("B", "app", "unsaved changes"),)
    assert [child.id for child in features.feature("P").children] == ["A", "B"]
    features.cleanup_resolved("B")
    features.cleanup_resolved("B")
    assert features.cleanup_pending() == ()


def test_change_keeps_a_writer_that_held_the_lock_first():
    ports = folder_case()
    ports.features.cut("A", "P", "web", ())

    @contextmanager
    def after_another_cut(path):
        ports.features.cut("C", "P", "web", ())
        with ports.file_lock(path):
            yield

    LocalFeatures(ports.files, Path("/features.json"), after_another_cut).close("A")
    states = [(child.id, child.state) for child in ports.features.feature("P").children]
    assert states == [("A", "closed"), ("C", "open")]


def test_main_exits_with_the_feature_code(capsys):
    ports = memory()
    ports.manifest_scope = nullcontext
    command = Mock(side_effect=FeatureError(5, "feature store broken"))
    ports.dispatch = lambda: (lambda manifest, create: object(), {"zone-push": command})
    with pytest.raises(SystemExit) as refused:
        main(lambda: ports, ["team.toml", "zone-push", "app"])
    assert refused.value.code == 5
    assert "feature store broken" in capsys.readouterr().err
