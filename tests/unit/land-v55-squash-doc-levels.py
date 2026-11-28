"""A squash message carries the highest Doc-Level for each document it changes, and drops the line for one it does
not."""
import importlib
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_squash_doc_levels")


@pytest.mark.parametrize(
    "message, members, changed, expected",
    [
        pytest.param(
            "land the thing",
            "fix a\n\nDoc-Level: docs/A.md minor\nfix b\n\nDoc-Level: docs/A.md major\n",
            {"docs/A.md"},
            "land the thing\n\nDoc-Level: docs/A.md major",
            id="highest-level-for-one-document",
        ),
        pytest.param(
            "land the thing",
            "one\n\nDoc-Level: docs/A.md minor\ntwo\n\nDoc-Level: docs/B.md patch\n",
            {"docs/A.md", "docs/B.md"},
            "land the thing\n\nDoc-Level: docs/A.md minor\nDoc-Level: docs/B.md patch",
            id="levels-for-two-documents",
        ),
        pytest.param(
            "squash zone/app\n\nDoc-Level: docs/A.md major",
            "x\n\nDoc-Level: docs/A.md minor\n",
            {"docs/A.md"},
            "squash zone/app\n\nDoc-Level: docs/A.md major",
            id="message-already-states-highest",
        ),
        pytest.param(
            "land the thing",
            "fix\n\nDoc-Level: docs/B.md major\n",
            {"docs/A.md"},
            "land the thing",
            id="untouched-member-document-not-added",
        ),
        pytest.param(
            "land the thing\n\nDoc-Level: docs/B.md minor",
            "x\n",
            {"docs/A.md"},
            "land the thing",
            id="untouched-message-document-dropped",
        ),
    ],
)
def test_with_doc_levels(message, members, changed, expected):
    assert cl.with_doc_levels(message, members, changed) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
