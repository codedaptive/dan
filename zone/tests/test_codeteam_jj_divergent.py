"""Tests for the exported divergent-change error."""

import importlib.util
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_divergent_test", Path(__file__).resolve().parents[2] / "share" / "codeteam_jj.py"
)
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)


@pytest.mark.parametrize("change,options,retry", [
    pytest.param("nxrrlxty", {}, "squash", id="default"),
    pytest.param("ID", {"retry": "squash-withdraw"}, "squash-withdraw", id="withdraw"),
])
def test_divergent_error_contract(change, options, retry):
    error = jj.Divergent(change, ["COMMIT1", "COMMIT2"], **options)
    assert isinstance(error, jj.JjError)
    assert error.change_id == change
    assert error.commits == ("COMMIT1", "COMMIT2")
    assert error.retry == retry
    assert all(token in str(error) for token in
               (change, "COMMIT1", "COMMIT2", "jj abandon <commit>", f"run {retry} again"))
