# codechi:test zut
import re

import pytest

from dan.manifest.check_branches import check_branches
from dan.model.errors import ManifestError


@pytest.mark.parametrize("text,message", [
    pytest.param('base = "develop-1.x"\n', None, id="no-branches"),
    pytest.param('base = "develop-2.x"\n[branches]\nlines = [{ develop = "develop-2.x", candidate = "candidate-2.x" }, { develop = "develop-1.x", candidate = "candidate-1.x" }]\n', None, id="two-lines"),
    pytest.param('base = "d"\n[[branches.lines]]\ndevelop = "d"\n', "branches.lines must be an inline array", id="array-table"),
    pytest.param('base = "d"\n[branches.lines]\ndevelop = "d"\n', "branches.lines must be an inline array", id="table"),
    pytest.param('base = "d"\n[branches]\nlines = [{ develop = "" }]\n', "branches.lines[0].develop must be a non-empty string", id="invalid-develop"),
    pytest.param('base = "develop-2.x"\n[branches]\nlines = [{ develop = "develop-1.x" }]\n', "base = 'develop-2.x' but branches.lines[0].develop = 'develop-1.x'", id="base-mismatch"),
    pytest.param('base = "d1"\n[branches]\nlines = [{ develop = "d1", candidate = "c1" }, { develop = "d2", candidate = "c2" }, { develop = "d3", candidate = "c3" }]\n', "branches.lines allows at most two candidates", id="three-candidates"),
    pytest.param('base = "d"\n[branches]\nlines = [{ develop = "d", main = "main" }]\n', "branches.lines[0].main", id="main-key"),
    pytest.param('base = "develop-1.x"\n[branches]\ncandidate = 2\n', "branches.candidate must be a non-empty string", id="flat-candidate"),
])
def test_check_branches(text, message):
    if message is None:
        assert check_branches(text) is None
    else:
        with pytest.raises(ManifestError, match=re.escape(message)):
            check_branches(text)
