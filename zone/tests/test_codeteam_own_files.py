import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from codeteam_own_files import codeteam_own_files


A = "a" * 40
B = "b" * 40
C = "c" * 40
L = "d" * 40
Z = "e" * 40


@pytest.mark.parametrize("record,has_jj,revset", [
    ({"bookmark": "zone/shared"}, True, "::@ ~ ::(zone/shared)"),
    ({"bookmark": "zone/shared", "merge_parents": [A, B]}, True,
     "::@ ~ ::(zone/shared|aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa|bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb)"),
    ({"bookmark": "zone/shared", "joined": True, "zone_boundary": Z, "base": C, "merge_parents": [L, B]}, True,
     "::@ ~ ::(eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee|bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb)"),
    ({"bookmark": "zone/shared", "joined": True, "base": C, "merge_parents": [L, B]}, True,
     "::@ ~ ::(cccccccccccccccccccccccccccccccccccccccc|bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb)"),
    ({"bookmark": "zone/shared", "joined": True, "zone_boundary": "bad", "base": "bad"}, True, None),
    ({"bookmark": "zone/shared", "merge_parents": []}, True, None),
    ({"bookmark": "zone/shared", "merge_parents": ["not-hex"]}, True, None),
    ({"bookmark": "zone/x-"}, True, None),
    ({}, True, None),
    ({"bookmark": "zone/shared"}, False, None),
], ids=["before-join", "before-join-parents", "joined-boundary", "joined-base",
        "joined-no-boundary", "empty-parents", "invalid-parent", "invalid-bookmark",
        "missing-bookmark", "no-jj"])
def test_codeteam_own_files(tmp_path, record, has_jj, revset):
    if has_jj:
        (tmp_path / ".jj").mkdir()
    run = Mock(return_value=SimpleNamespace(returncode=0, stdout="b.txt\na.txt\n\nb.txt\n"))
    report = Mock()
    result = codeteam_own_files(tmp_path, record, timeout=30, report=report, run=run)
    if revset is None:
        assert result is None
        run.assert_not_called()
        report.assert_called_once()
        assert isinstance(report.call_args.args[0], str)
        assert len(report.call_args.args[0].splitlines()) == 1
    else:
        assert result == ["a.txt", "b.txt"]
        run.assert_called_once_with(
            ["jj", "log", "-R", str(tmp_path), "--no-graph", "-r", revset,
             "-T", 'self.diff().files().map(|e| e.path() ++ "\\n").join("")'],
            cwd=tmp_path, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
        )
        report.assert_not_called()
