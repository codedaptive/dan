# codechi:test zut
import pytest

from dan.model.errors import JjError
from dan.wujiflow.message import caller_text, request_lines


@pytest.mark.parametrize("message,expected_caller,expected_requests", [
    pytest.param(
        "fs: file times kept across moves\n\n"
        "File times survive moves.\n\n"
        "- fs-times-read: read mtimes\n"
        "- fs-times-write: write mtimes; keep atime\n\n"
        "FIX-FORWARD: crates/folders/src/x.rs:1 sev 3 (folders) bug: first\n"
        "FIX-FORWARD: crates/folders/src/x.rs:2 sev 3 (folders) bug: second\n"
        "FIX-FORWARD: crates/folders/src/x.rs:3 sev 3 (folders) bug: third\n"
        "FIX-FORWARD: crates/folders/src/x.rs:4 sev 3 (folders) bug: fourth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:5 sev 3 (folders) bug: fifth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:6 sev 3 (folders) bug: sixth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:7 sev 3 (folders) bug: seventh\n"
        "FIX-FORWARD: crates/folders/src/x.rs:8 sev 3 (folders) bug: eighth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:9 sev 3 (folders) bug: ninth\n"
        "Wuji-Change-Id: abcdef0123456789abcdef0123456789\n"
        "Wuji-Zone: folders\n"
        "Wuji-Squash-Of: 0123456789abcdef0123456789abcdef01234567\n",
        "fs: file times kept across moves\n\n"
        "File times survive moves.\n\n"
        "FIX-FORWARD: crates/folders/src/x.rs:1 sev 3 (folders) bug: first\n"
        "FIX-FORWARD: crates/folders/src/x.rs:2 sev 3 (folders) bug: second\n"
        "FIX-FORWARD: crates/folders/src/x.rs:3 sev 3 (folders) bug: third\n"
        "FIX-FORWARD: crates/folders/src/x.rs:4 sev 3 (folders) bug: fourth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:5 sev 3 (folders) bug: fifth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:6 sev 3 (folders) bug: sixth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:7 sev 3 (folders) bug: seventh\n"
        "FIX-FORWARD: crates/folders/src/x.rs:8 sev 3 (folders) bug: eighth\n"
        "FIX-FORWARD: crates/folders/src/x.rs:9 sev 3 (folders) bug: ninth",
        ["- fs-times-read: read mtimes", "- fs-times-write: write mtimes; keep atime"],
        id="fs-times-6be190839",
    ),
    pytest.param(
        "folders: 1 requests\n\n- fs-sweep: sweep stale folders\n\n"
        "Wuji-Change-Id: abcdef0123456789abcdef0123456789\n"
        "Wuji-Zone: folders\n"
        "Wuji-Squash-Of: 0123456789abcdef0123456789abcdef01234567\n",
        "folders: 1 requests", ["- fs-sweep: sweep stale folders"], id="old-2db1a0b8c",
    ),
    pytest.param(
        "subject\n\nBody text.\n\n- r1: a\n- r2: b\n\n"
        "Wuji-Change-Id: k\nWuji-Zone: folders\nWuji-Squash-Of: abc\n",
        "subject\n\nBody text.", ["- r1: a", "- r2: b"], id="own-paragraph",
    ),
    pytest.param(
        "subject\n\nFIX-FORWARD: x\n- r1: a\n"
        "Wuji-Change-Id: k\nWuji-Zone: folders\nWuji-Squash-Of: abc\n",
        "subject\n\nFIX-FORWARD: x", ["- r1: a"], id="mixed-into-trailers",
    ),
    pytest.param(
        "subject\n\n- r1: a\n\nFIX-FORWARD: first\nDoc-Level: docs/SPEC.md minor\n"
        "FIX-FORWARD: second\nFIX-FORWARD: third\n"
        "Wuji-Change-Id: k\nWuji-Zone: folders\nWuji-Squash-Of: abc\n",
        "subject\n\nFIX-FORWARD: first\nDoc-Level: docs/SPEC.md minor\n"
        "FIX-FORWARD: second\nFIX-FORWARD: third",
        ["- r1: a"], id="fix-forward-order",
    ),
    pytest.param(
        "subject\n\n- r1: a\n\n"
        "Wuji-Change-Id: k\nWuji-Zone: folders\nWuji-Squash-Of: abc\nCo-Authored-By: A <a@example.com>\n",
        "subject", ["- r1: a"], id="hook-trailer-after",
    ),
    pytest.param(
        "subject\n\nFIX-FORWARD: x\n- r1: a\nWuji-Change-Id: k\nWuji-Zone: folders\nSigned-off-by: A\n",
        "subject\n\nFIX-FORWARD: x", ["- r1: a"], id="hook-trailer-glued",
    ),
    pytest.param("subject\n\n- r1: a\n", "subject\n\n- r1: a", [], id="no-trailers"),
])
def test_squash_message(message, expected_caller, expected_requests):
    assert caller_text(message) == expected_caller
    assert request_lines(message) == expected_requests


@pytest.mark.parametrize("message,malformed", [
    pytest.param(
        "subject\n\n- r1: a\n- r2 without subject\n\n"
        "Wuji-Change-Id: k\nWuji-Zone: folders\nWuji-Squash-Of: abc\n",
        "- r2 without subject", id="no-colon-in-paragraph",
    ),
    pytest.param(
        "subject\n\n- : a\n\nWuji-Change-Id: k\nWuji-Zone: folders\nWuji-Squash-Of: abc\n",
        "- : a", id="empty-request-name",
    ),
    pytest.param(
        "subject\n\n- r0: a\n\nFIX-FORWARD: x\n- r1\nWuji-Change-Id: k\n",
        "- r1", id="no-colon-in-trailer-block",
    ),
])
def test_request_lines_rejects_malformed(message, malformed):
    assert malformed in caller_text(message)
    with pytest.raises(JjError) as error:
        request_lines(message)
    assert malformed in str(error.value)
