import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_doc_fix_refusal import doc_fix_refusal


@pytest.mark.parametrize("facts,present,absent", [
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": False,
                  "head": "aaaaaaaaaaaa", "tip": "bbbbbbbbbbbb", "changed": [],
                  "outside": ["outside.md"], "code": ["code.py"]},
                 ["docfix", "feature", "its tree is not on its branch", "put it back first"],
                 ["outside.md", "code.py"], id="wrong-branch"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "0123456789abcdef", "tip": "fedcba9876543210", "changed": [],
                  "outside": ["outside.md"], "code": ["code.py"]},
                 ["docfix", "0123456789", "fedcba9876", "not its reviewed tip"],
                 ["outside.md", "code.py"], id="wrong-head"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "old", "tip": "old", "changed": [], "outside": ["outside.md"], "code": ["code.py"]},
                 ["docfix", "nothing to commit"], ["outside.md", "code.py"], id="empty-delta"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "old", "tip": "old", "changed": ["a.md", "b.md", "code.py"],
                  "outside": ["a.md", "b.md"], "code": ["code.py"]},
                 ["a.md", "b.md", "outside its zone"], ["code.py"], id="outside-before-code"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "old", "tip": "old", "changed": ["a.py", "b.rs"], "outside": [], "code": ["a.py", "b.rs"]},
                 ["a.py", "b.rs", "D412", "not comment- or doc-only"], [], id="code-files"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "old", "tip": "old", "changed": ["tests/unit/test_x.py"],
                  "outside": [], "code": [], "unit_moves": ["tests/unit/test_x.py"]},
                 ["tests/unit/test_x.py", "moves tests into the unit group"], [], id="unit-move"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "old", "tip": "old", "changed": ["tests/unit/test_x.py"],
                  "outside": ["outside.py"], "code": ["tests/unit/test_x.py"], "unit_moves": ["tests/unit/test_x.py"]},
                 ["outside.py", "outside its zone"], ["tests/unit/test_x.py"], id="outside-before-unit"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "old", "tip": "old", "changed": ["tests/unit/test_x.py"],
                  "outside": [], "code": ["tests/unit/test_x.py"], "unit_moves": ["tests/unit/test_x.py"]},
                 ["tests/unit/test_x.py", "moves tests into the unit group"], ["D412"], id="unit-before-code"),
    pytest.param({"wo": "docfix", "branch": "feature", "on_branch": True,
                  "head": "old", "tip": "old", "changed": ["guide.md", "comment.py"], "outside": [], "code": []},
                 None, [], id="docs-allowed"),
])
def test_doc_fix_refusal(facts, present, absent):
    reason = doc_fix_refusal(facts)
    if present is None:
        assert reason is None
    else:
        assert reason is not None
        for token in present:
            assert token in reason
        for token in absent:
            assert token not in reason
