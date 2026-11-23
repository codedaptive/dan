"""A squash message carries the highest Doc-Level for each member document."""
import importlib
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_squash_doc_levels", run=None)


@pytest.mark.parametrize(
    "message, members, expected",
    [
        pytest.param(
            "land the thing",
            "fix a\n\nDoc-Level: docs/A.md minor\nfix b\n\nDoc-Level: docs/A.md major\n",
            "land the thing\n\nDoc-Level: docs/A.md major",
            id="highest-level-for-one-document",
        ),
        pytest.param(
            "land the thing",
            "one\n\nDoc-Level: docs/A.md minor\ntwo\n\nDoc-Level: docs/B.md patch\n",
            "land the thing\n\nDoc-Level: docs/A.md minor\nDoc-Level: docs/B.md patch",
            id="levels-for-two-documents",
        ),
        pytest.param(
            "squash zone/app\n\nDoc-Level: docs/A.md major",
            "x\n\nDoc-Level: docs/A.md minor\n",
            "squash zone/app\n\nDoc-Level: docs/A.md major",
            id="message-already-states-highest",
        ),
    ],
)
def test_with_doc_levels(message, members, expected):
    assert cl.with_doc_levels(message, members) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
