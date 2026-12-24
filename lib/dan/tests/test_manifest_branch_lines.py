# codechi:test zut
import pytest

from dan.manifest.branch_lines import branch_lines
from dan.manifest.branch_lines_mismatch import branch_lines_mismatch
from dan.model.branch_line import BranchLine
from dan.model.errors import ManifestError

ONE = [{"develop": "develop-1.x", "candidate": "candidate-1.x"}]


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"base": "develop-1.x"}, [BranchLine("develop-1.x", None)], id="only-base"),
    pytest.param({"base": "develop-1.x", "branches": {"develop": "dev", "candidate": "candidate-1.x", "main": "main"}},
                 [BranchLine("develop-1.x", "candidate-1.x")], id="base-plus-flat-keys"),
    pytest.param({"base": "develop-1.x", "branches": {"lines": ONE}},
                 [BranchLine("develop-1.x", "candidate-1.x")], id="one-line"),
    pytest.param({"base": "develop-2.x", "branches": {"lines": [
        {"develop": "develop-2.x", "candidate": "candidate-2.x"}, {"develop": "develop-1.x"}]}},
        [BranchLine("develop-2.x", "candidate-2.x"), BranchLine("develop-1.x", None)], id="two-lines-in-order"),
])
def test_branch_lines(manifest, expected):
    assert branch_lines(manifest) == expected


@pytest.mark.parametrize("lines,key", [
    pytest.param({"develop": "develop-1.x"}, "branches.lines", id="lines-not-a-list"),
    pytest.param([], "branches.lines", id="lines-empty"),
    pytest.param(["develop-1.x"], "branches.lines[0]", id="entry-not-a-table"),
    pytest.param([{"candidate": "candidate-1.x"}], "branches.lines[0].develop", id="develop-missing"),
    pytest.param([{"develop": ""}], "branches.lines[0].develop", id="develop-empty"),
    pytest.param([{"develop": 1}], "branches.lines[0].develop", id="develop-not-a-string"),
    pytest.param([{"develop": "d", "candidate": 2}], "branches.lines[0].candidate", id="candidate-not-a-string"),
    pytest.param([{"develop": "d", "main": "main"}], "branches.lines[0].main", id="main-key"),
    pytest.param([{"develop": "d"}, {"develop": "d"}], "branches.lines[1].develop", id="duplicate-develop"),
])
def test_branch_lines_malformed(lines, key):
    with pytest.raises(ManifestError, match=key.replace("[", r"\[").replace("]", r"\]")):
        branch_lines({"base": "d", "branches": {"lines": lines}})


@pytest.mark.parametrize("branches", [
    pytest.param({"candidate": 2}, id="non-string"),
    pytest.param({"candidate": ""}, id="empty"),
    pytest.param({"lines": ONE, "candidate": 2}, id="lines-non-string"),
    pytest.param({"lines": ONE, "candidate": ""}, id="lines-empty"),
])
def test_branch_lines_flat_candidate(branches):
    with pytest.raises(ManifestError, match="branches.candidate must be a non-empty string"):
        branch_lines({"base": "develop-1.x", "branches": branches})


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"base": "develop-1.x"}, None, id="no-lines"),
    pytest.param({"base": "develop-1.x", "branches": {"lines": ONE}}, None, id="flat-keys-absent"),
    pytest.param({"base": "develop-1.x", "branches": {"lines": ONE, "develop": "develop-1.x",
                                                      "candidate": "candidate-1.x", "main": "main"}},
                 None, id="flat-keys-and-base-match"),
    pytest.param({"base": "develop-2.x", "branches": {"lines": ONE}},
                 "base = 'develop-2.x' but branches.lines[0].develop = 'develop-1.x'", id="base-mismatch"),
    pytest.param({"branches": {"lines": ONE}},
                 "base is absent but branches.lines[0].develop = 'develop-1.x'", id="base-absent"),
    pytest.param({"base": "develop-1.x", "branches": {"lines": ONE, "develop": "dev"}},
                 "branches.develop = 'dev' but branches.lines[0].develop = 'develop-1.x'", id="develop-mismatch"),
    pytest.param({"base": "develop-1.x", "branches": {"lines": ONE, "candidate": "cand"}},
                 "branches.candidate = 'cand' but branches.lines[0].candidate = 'candidate-1.x'",
                 id="candidate-mismatch"),
    pytest.param({"base": "develop-1.x", "branches": {"lines": [{"develop": "develop-1.x"}], "candidate": "cand"}},
                 "branches.candidate = 'cand' but branches.lines[0].candidate is absent", id="candidate-not-in-line"),
])
def test_branch_lines_mismatch(manifest, expected):
    assert branch_lines_mismatch(manifest) == expected
