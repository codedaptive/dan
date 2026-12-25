# codechi:test zut
import pytest


@pytest.mark.parametrize("draft,sent,expected", [
    pytest.param("[Pasted text #1 +5 lines]to procio: Filed: xwtmnsvutltnrrpql (reply)",
                 "[codeteam] 2 messages for you, oldest first:\n\nfrom orc\nfirst\n\n"
                 "from other\nto procio: Filed: xwtmnsvutltnrrpql\n(reply)", True, id="tao"),
    pytest.param("[Pasted text #25 +7 lines]", "a\nb\nc\nd\ne\nf\ng\nh", True, id="placeholder-only"),
    pytest.param("[Pasted text #1 +5 lines]", "a\nb\nc", False, id="too-many-lines"),
    pytest.param("[codeteam] from orc Please check the record (Reply)",
                 "[codeteam] from orc\nPlease check the record\n(Reply)", True, id="joined"),
    pytest.param("[codeteam] from orc Please che ck the record (Reply)",
                 "[codeteam] from orc\nPlease check the record\n(Reply)", True, id="mid-word-wrap"),
    pytest.param("No, go back", "[codeteam] Please check the record", False, id="person"),
    pytest.param("ok", "[codeteam] Please look at the record", False, id="short-substring"),
    pytest.param("", "[codeteam] Please check the record", False, id="empty-draft"),
    pytest.param("[Pasted text #1]", None, False, id="none-sent"),
    pytest.param("[Pasted text #1]", "", False, id="empty-sent"),
    pytest.param("[Pasted text #1]", "a message", False, id="placeholder-without-lines"),
    pytest.param("[Pasted text #1 +5 lines]", "a\nb\nc\nd\ne\nf\ng\nh", False, id="placeholder-fewer-lines"),
    pytest.param("Please check the record", "before Please check the record after", False, id="fragment-not-tail"),
    pytest.param("[Pasted text #1 +3 lines].", "a\nb\nc\nd.", False, id="placeholder-short-tail"),
    pytest.param("[Pasted text #1 +2 lines]middle[Pasted text #2 +2 lines]",
                 "before\n\nmiddle\n\nafter", False, id="multiple-placeholders"),
    pytest.param("[Pasted text #1 +2 lines]middle[Pasted text #2 +2 lines]",
                 "before\nmiddle\nafter", False, id="summed-lines"),
    pytest.param("[Pasted text #1]unrelated", "a different message", False, id="tail-mismatch"),
])
def test_own_paste(draft, sent, expected):
    from dan.scheduler.own_paste import own_paste

    assert own_paste(draft, sent) is expected
