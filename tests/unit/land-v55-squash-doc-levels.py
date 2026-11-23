"""First squash carries the highest Doc-Level for each member document."""
import importlib
import subprocess
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_squash_doc_levels", run=AssertionError("unexpected subprocess"))


@pytest.mark.parametrize(
    "descriptions, expected, excluded",
    [
        pytest.param(
            "fix a\n\nDoc-Level: docs/A.md minor\nfix b\n\nDoc-Level: docs/A.md major\n",
            {"Doc-Level: docs/A.md major"},
            {"Doc-Level: docs/A.md minor"},
            id="highest-level-for-one-document",
        ),
        pytest.param(
            "one\n\nDoc-Level: docs/A.md minor\ntwo\n\nDoc-Level: docs/B.md patch\n",
            {"Doc-Level: docs/A.md minor", "Doc-Level: docs/B.md patch"},
            set(),
            id="levels-for-two-documents",
        ),
    ],
)
def test_first_squash_carries_doc_levels(tmp_path, monkeypatch, descriptions, expected, excluded):
    made = SimpleNamespace(change_id="fullchange", commit_id="commit", conflicted=False)
    jj = SimpleNamespace(
        JjError=RuntimeError,
        zit_lock=Mock(return_value=nullcontext()),
        squash_out=Mock(return_value=None),
        squash=Mock(return_value=made),
        rework=Mock(return_value=made),
        _log=Mock(return_value=descriptions),
    )
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=tmp_path))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path))
    monkeypatch.setattr(cl, "find_finding", Mock(return_value={"state": "open"}))
    monkeypatch.setattr(cl, "record_fixes", Mock(), raising=False)
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    team = SimpleNamespace(repo=tmp_path, m={"base": "main"})
    a = SimpleNamespace(zone="app", message="land the thing", fixes=[])

    cl.cmd_squash(team, a)

    lines = jj.squash.call_args.args[4].splitlines()
    assert "land the thing" in lines
    assert expected <= set(lines)
    assert not excluded.intersection(lines)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
