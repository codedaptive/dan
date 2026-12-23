# codechi:test zut
import pytest

from dan.buildq.slot.client import gated

LEVELS = ["zut", "zit", "rit"]


@pytest.mark.parametrize("args, levels, expected", [
    pytest.param(["prove", "--help"], None, False, id="help-ungated"),
    pytest.param(["prove", "-h"], None, False, id="short-help-ungated"),
    pytest.param(["prove", "--level", "zut", "--plan"], None, False, id="plan-ungated"),
    pytest.param(["prove", "--level", "zut"], None, True, id="plain-prove-gated"),
    pytest.param(["prove", "--level", "zut", "--", "--plan"], None, True, id="plan-after-separator-gated"),
    pytest.param(["tests-for", "lib/x.py", "--json"], None, False, id="tests-for-ungated"),
    pytest.param(["tests-for", "--level", "zut", "lib/x.py"], None, False, id="tests-for-level-ungated"),
    pytest.param(["proven", "--json"], None, False, id="proven-ungated"),
    pytest.param(["show", "20261219-190114"], None, False, id="show-ungated"),
    pytest.param(["prove", "--level", "bogus"], LEVELS, False, id="unknown-level-ungated"),
    pytest.param(["prove", "--level=bogus"], LEVELS, False, id="unknown-level-equals-ungated"),
    pytest.param(["prove", "--level", "zut"], LEVELS, True, id="zut-gated"),
    pytest.param(["prove", "--level", "zit"], LEVELS, True, id="zit-gated"),
    pytest.param(["prove", "--level=rit"], LEVELS, True, id="rit-gated"),
    pytest.param(["prove", "--level", "validation"], LEVELS, False, id="undeclared-validation-ungated"),
    pytest.param(["prove", "--level", "validation"], [*LEVELS, "validation"], True, id="declared-validation-gated"),
    pytest.param(["prove", "--level", "bogus"], None, True, id="no-levels-known-gated"),
    pytest.param(["prove", "--level", "bogus"], [], True, id="empty-levels-gated"),
    pytest.param(["prove", "--", "--level", "bogus"], LEVELS, True, id="level-after-separator-gated"),
    pytest.param(["prove"], LEVELS, True, id="no-level-gated"),
    pytest.param(["prove", "--level", "bogus", "--level", "zut"], LEVELS, True, id="unknown-then-declared-gated"),
    pytest.param(["prove", "--level", "zut", "--level", "bogus"], LEVELS, True, id="declared-then-unknown-gated"),
    pytest.param(["prove", "--level", "bogus", "--level", "other"], LEVELS, False, id="all-unknown-ungated"),
])
def test_gated_ccjin(args, levels, expected):
    assert gated("ccjin", args, levels) is expected


@pytest.mark.parametrize("args, expected", [
    pytest.param(["check"], True, id="check-gated"),
    pytest.param(["c"], True, id="c-gated"),
    pytest.param(["clippy"], True, id="clippy-gated"),
    pytest.param(["+stable", "clippy"], True, id="stable-clippy-gated"),
    pytest.param(["clippy", "--all-targets", "--", "-D", "warnings"], True, id="clippy-all-targets-gated"),
    pytest.param(["check", "--manifest-path", "x/Cargo.toml"], True, id="check-manifest-path-gated"),
    pytest.param(["check", "--", "--version"], True, id="check-version-after-separator-gated"),
    pytest.param(["build"], True, id="build-gated"),
    pytest.param(["check", "--help"], False, id="check-help-ungated"),
    pytest.param(["clippy", "--version"], False, id="clippy-version-ungated"),
    pytest.param(["check", "-V"], False, id="check-short-version-ungated"),
    pytest.param(["metadata"], False, id="metadata-ungated"),
    pytest.param(["locate-project", "--workspace"], False, id="locate-project-ungated"),
])
def test_gated_cargo(args, expected):
    assert gated("cargo", args) is expected
