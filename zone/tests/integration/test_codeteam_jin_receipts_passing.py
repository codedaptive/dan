import json
import subprocess
from types import SimpleNamespace

import pytest

import codeteam_jin_receipts_passing as mod


RECEIPT = "validation/jin/a-check/1234567890abcdef.json"
TESTS = "validation/jin/a-check/tests-abcdef0123456789.txt"
WRONG = "validation/jin/a-check/0123456789abcdef.json"
NOTES = "validation/jin/a-check/notes.txt"
REMOVED = "validation/jin/a-check/fedcba9876543210.json"
REMOVED_NOTES = "validation/jin/a-check/notes.json"
REMOVED_TESTS = "validation/jin/a-check/tests-fedcba9876543210.txt"
UNNAMED = "validation/jin/a-check/tests-0123456789abcdef.txt"
DEEP = "validation/jin/a-check/nested/1234567890abcdef.json"
OTHER = "validation/jin/other/1234567890abcdef.json"


@pytest.mark.parametrize(
    "files,expected,scenario",
    [
        pytest.param([RECEIPT], {RECEIPT}, "normal", id="accepted-receipt"),
        pytest.param([RECEIPT, TESTS], {RECEIPT, TESTS}, "normal", id="receipt-and-tests"),
        pytest.param([WRONG], set(), "normal", id="present-wrong-name"),
        pytest.param([NOTES], set(), "normal", id="hand-written-notes"),
        pytest.param([REMOVED, RECEIPT], {REMOVED, RECEIPT}, "normal", id="removed-hex-receipt"),
        pytest.param([REMOVED], set(), "store-only", id="removed-no-accepted-receipt"),
        pytest.param([REMOVED, RECEIPT], {RECEIPT}, "head-notes", id="removed-receipt-head-notes-only"),
        pytest.param([REMOVED, RECEIPT], {REMOVED, RECEIPT}, "head-old", id="removed-receipt-head-holds-old"),
        pytest.param([REMOVED_NOTES, RECEIPT], {RECEIPT}, "normal", id="removed-notes-json"),
        pytest.param([REMOVED_TESTS, RECEIPT], {REMOVED_TESTS, RECEIPT}, "normal", id="removed-tests-list"),
        pytest.param([REMOVED, RECEIPT], {RECEIPT}, "head-lacks", id="removed-receipt-head-lacks"),
        pytest.param([REMOVED_TESTS, RECEIPT], {RECEIPT}, "head-lacks", id="removed-tests-head-lacks"),
        pytest.param([REMOVED, RECEIPT], {RECEIPT}, "head-tree", id="removed-receipt-head-tree"),
        pytest.param([UNNAMED, RECEIPT], {RECEIPT}, "normal", id="unnamed-tests-list"),
        pytest.param([DEEP, RECEIPT], {RECEIPT}, "normal", id="deeper-path"),
        pytest.param([OTHER], set(), "normal", id="folder-without-accepted-row"),
        pytest.param([RECEIPT], set(), "store-only", id="in-store-only"),
        pytest.param([RECEIPT], set(), "duplicate", id="receipt-in-two-folders"),
        pytest.param([RECEIPT, TESTS], {RECEIPT, TESTS}, "different-id", id="folder-differs-from-id"),
        pytest.param([RECEIPT], set(), "non-json", id="non-json-status"),
        pytest.param([RECEIPT], set(), "non-list", id="checks-not-list"),
        pytest.param([RECEIPT], {RECEIPT}, "str", id="tree-as-str"),
        pytest.param([RECEIPT], {RECEIPT}, "normal", id="tree-as-path"),
        pytest.param([DEEP, "validation/jin/a-check"], set(), "no-shape", id="no-shaped-path"),
        pytest.param([RECEIPT], set(), "not-found", id="ccjin-not-found"),
        pytest.param([RECEIPT], set(), "non-string-id", id="non-string-id"),
        pytest.param(["validation/jin/a-check/.json"], set(), "empty-receipt", id="empty-receipt"),
    ],
)
def test_jin_receipts_passing(tmp_path, monkeypatch, files, expected, scenario):
    receipt = tmp_path / RECEIPT
    receipt.parent.mkdir(parents=True)
    receipt.write_text(json.dumps({"tests": {"list": "abcdef0123456789"}}))
    for name in (TESTS, WRONG, NOTES, UNNAMED):
        (tmp_path / name).write_text("present\n")
    if scenario == "duplicate":
        (tmp_path / OTHER).parent.mkdir()
        (tmp_path / OTHER).write_text(receipt.read_text())

    row = {"id": "a-check", "receipt": "1234567890abcdef"}
    if scenario == "store-only":
        row["in_store_only"] = True
    elif scenario == "different-id":
        row["id"] = "A-Check"
    elif scenario == "non-string-id":
        row["id"] = 42
    elif scenario == "empty-receipt":
        row["receipt"] = ""
        (receipt.parent / ".json").write_text("{}")
    status = {"checks": {} if scenario == "non-list" else [row]}
    stdout = "not json" if scenario == "non-json" else json.dumps(status)
    calls = []

    def find_tool(name):
        assert name == "ccjin"
        return (None if scenario == "not-found" else "/tools/ccjin", [])

    def run(*args, **kwargs):
        calls.append((args, kwargs))
        argv = args[0]
        if argv[0] == "git":
            assert argv == ["git", "ls-tree", "HEAD", "validation/jin/a-check/"]
            assert kwargs == {"cwd": tree, "stdin": subprocess.DEVNULL, "capture_output": True, "text": True}
            entry = {
                "head-lacks": "",
                "head-tree": f"040000 tree {'a' * 40}\t{RECEIPT}\n",
                "head-old": f"100644 blob {'a' * 40}\t{REMOVED}\n",
                "head-notes": f"100644 blob {'a' * 40}\t{REMOVED_NOTES}\n",
            }.get(scenario, f"100644 blob {'a' * 40}\t{RECEIPT}\n")
            return SimpleNamespace(stdout=entry)
        return SimpleNamespace(stdout=stdout, returncode=2)

    monkeypatch.setattr(mod, "find_tool", find_tool)
    monkeypatch.setattr(mod.subprocess, "run", run)
    tree = str(tmp_path) if scenario == "str" else tmp_path
    assert mod.jin_receipts_passing(tree, files) == expected
    if scenario in ("no-shape", "not-found"):
        assert calls == []
    else:
        assert [call for call in calls if call[0][0][0] == "/tools/ccjin"] == [
            ((["/tools/ccjin", "status", "--json"],), {
                "cwd": tree, "stdin": subprocess.DEVNULL, "capture_output": True, "text": True,
            })
        ]
