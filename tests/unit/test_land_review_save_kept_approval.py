# codechi:test rit
"""A retained approval preserves its reviewed commit and reports the reason."""


from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.approval.retention as subject
import pytest
from land_review_cases import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "kept,moved,how,output",
    [
        (("re-record-fix", "R"), False, "re-record-fix", "re-recorded id C (only the recorded fix since R)\n"),
        (("re-record", "A"), True, "re-record", "re-recorded id C (moved, no change since A)\n"),
        (("re-record-fix", "R"), True, "re-record-fix", "re-recorded id C (moved, only the recorded fix since R)\n"),
    ],
    ids=["fix", "moved-unchanged", "moved-fix"],
)
def test_save_kept_approval(ports, monkeypatch, capsys, kept, moved, how, output):
    team = SimpleNamespace(repo=Path("repo"), root=Path("/team"))
    monkeypatch.setattr(ports, "save_approval", Mock())
    subject.save_kept_approval(ports, team, "app", "id", "C", kept, "A", moved=moved)
    ports.save_approval.assert_called_once_with(team, "app", "C", how, "A")
    assert capsys.readouterr().out == output
