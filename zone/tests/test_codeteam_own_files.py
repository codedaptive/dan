from unittest.mock import Mock

import pytest

from codeteam_own_files import codeteam_own_files


A = "a" * 40
B = "b" * 40
C = "c" * 40
L = "d" * 40
Z = "e" * 40


@pytest.mark.parametrize("record,field", [
    ({"bookmark": "zone/shared", "joined": True, "zone_boundary": "bad", "base": "bad"}, "zone_boundary"),
    ({"bookmark": "zone/shared", "merge_parents": []}, "merge_parents"),
    ({"bookmark": "zone/shared", "merge_parents": ["not-hex"]}, "merge_parents"),
    ({"bookmark": "zone/x-"}, "bookmark"),
    ({}, "bookmark"),
    ({"bookmark": "zone/shared", "joined": True, "zone_boundary": "bad", "base": C,
      "merge_parents": [L, B]}, "zone_boundary"),
    ({"bookmark": "zone/a..b"}, "bookmark"),
    ({"bookmark": "-zone"}, "bookmark"),
    ({"bookmark": "zone/shared", "joined": True, "base": "bad"}, "base"),
], ids=[
    "joined-invalid-boundary-invalid-base", "empty-parents", "invalid-parent", "invalid-bookmark", "missing-bookmark",
    "joined-invalid-boundary-valid-base", "bookmark-double-dot", "bookmark-leading-dash",
    "joined-no-boundary-invalid-base"])
def test_codeteam_own_files(tmp_path, record, field):
    (tmp_path / ".jj").mkdir()
    run = Mock()
    report = Mock()
    result = codeteam_own_files(tmp_path, record, timeout=30, report=report, run=run)
    assert result is None
    run.assert_not_called()
    report.assert_called_once()
    assert isinstance(report.call_args.args[0], str)
    assert len(report.call_args.args[0].splitlines()) == 1
    assert field in report.call_args.args[0]
