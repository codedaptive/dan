import json

import pytest

from dan.jin.crossing import passing



@pytest.mark.parametrize("hash_value, earlier_list, expected", [
    pytest.param("abcdef0123456789", "fedcba9876543210", {"validation/jin/a-check/tests-abcdef0123456789.txt"}, id="list"),
    pytest.param("fedcba9876543210", "fedcba9876543210", {"validation/jin/a-check/tests-fedcba9876543210.txt"}, id="earlier-list"),
    pytest.param("0123456789abcdef", "fedcba9876543210", set(), id="neither"),
    pytest.param("0123456789abcdef", None, set(), id="null-earlier-list"),
])
def test_jin_receipts_passing(tmp_path, shared_files, hash_value, earlier_list, expected):
    folder = tmp_path / "validation/jin/a-check"
    shared_files.ensure_folder(folder)
    shared_files.write(folder / "1234567890abcdef.json", json.dumps({"tests": {
        "earlier_list": earlier_list, "failures": [], "list": "abcdef0123456789",
        "missing": [], "not_counted": True,
    }}))
    name = f"validation/jin/a-check/tests-{hash_value}.txt"
    shared_files.write(tmp_path / name, "present\n")
    assert passing(tmp_path, [name], exists=shared_files.exists, read_text=shared_files.read_text,
                   status=lambda root: {"checks": [{"id": "a-check", "receipt": "1234567890abcdef"}]},
                   matches=shared_files.glob, head_blobs=lambda *_: ()) == expected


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
def test_accepted_receipts(tmp_path, shared_files, files, expected, scenario):
    receipt = tmp_path / RECEIPT
    shared_files.ensure_folder(receipt.parent)
    shared_files.write(receipt, json.dumps({"tests": {"list": "abcdef0123456789"}}))
    for name in (TESTS, WRONG, NOTES, UNNAMED):
        shared_files.write(tmp_path / name, "present\n")
    if scenario == "duplicate":
        shared_files.ensure_folder((tmp_path / OTHER).parent)
        shared_files.write(tmp_path / OTHER, shared_files.read_text(receipt))

    row = {"id": "a-check", "receipt": "1234567890abcdef"}
    if scenario == "store-only":
        row["in_store_only"] = True
    elif scenario == "different-id":
        row["id"] = "A-Check"
    elif scenario == "non-string-id":
        row["id"] = 42
    elif scenario == "empty-receipt":
        row["receipt"] = ""
        shared_files.write(receipt.parent / ".json", "{}")
    status = {"checks": {} if scenario == "non-list" else [row]}
    calls = []
    tree = str(tmp_path) if scenario == "str" else tmp_path

    def read_status(root):
        calls.append(root)
        return {} if scenario in ("not-found", "non-json") else status

    def head_blobs(root, prefix):
        assert root == tree
        assert prefix == "validation/jin/a-check/"
        return {"head-lacks": [], "head-tree": [], "head-old": [REMOVED],
                "head-notes": [REMOVED_NOTES]}.get(scenario, [RECEIPT])

    assert passing(tree, files, status=read_status, matches=shared_files.glob, head_blobs=head_blobs,
                   read_text=shared_files.read_text, exists=shared_files.exists) == expected
    assert calls == ([] if scenario == "no-shape" else [tree])
