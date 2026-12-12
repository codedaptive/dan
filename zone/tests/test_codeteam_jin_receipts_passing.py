import json
from types import SimpleNamespace

import pytest

import codeteam_jin_receipts_passing as mod


@pytest.mark.parametrize("hash_value, earlier_list, expected", [
    pytest.param("abcdef0123456789", "fedcba9876543210", {"validation/jin/a-check/tests-abcdef0123456789.txt"}, id="list"),
    pytest.param("fedcba9876543210", "fedcba9876543210", {"validation/jin/a-check/tests-fedcba9876543210.txt"}, id="earlier-list"),
    pytest.param("0123456789abcdef", "fedcba9876543210", set(), id="neither"),
    pytest.param("0123456789abcdef", None, set(), id="null-earlier-list"),
])
def test_jin_receipts_passing(tmp_path, monkeypatch, hash_value, earlier_list, expected):
    folder = tmp_path / "validation/jin/a-check"
    folder.mkdir(parents=True)
    (folder / "1234567890abcdef.json").write_text(json.dumps({"tests": {
        "earlier_list": earlier_list, "failures": [], "list": "abcdef0123456789",
        "missing": [], "not_counted": True,
    }}))
    name = f"validation/jin/a-check/tests-{hash_value}.txt"
    (tmp_path / name).write_text("present\n")
    monkeypatch.setattr(mod, "find_tool", lambda name: ("ccjin", []))
    monkeypatch.setattr(mod.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        stdout=json.dumps({"checks": [{"id": "a-check", "receipt": "1234567890abcdef"}]})))
    assert mod.jin_receipts_passing(tmp_path, [name]) == expected
