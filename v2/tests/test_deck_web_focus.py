"""Focus box detail layout at wide and narrow column widths."""
import pytest

from conftest import integration_only
from deck_support import Elements, call_js, classes, needs_node


SESSION = {
    "name": "Example", "effort": "high", "role": "orc",
    "cost": {"session_usd": 1.25, "seat_today_usd": 2.50},
    "recent": {
        "tools": [
            {"name": "Read", "summary": "alpha file"},
            {"name": "Write", "summary": "beta file"},
            {"name": "Bash", "summary": "gamma command"},
            {"name": "Edit", "summary": "delta file"},
            {"name": "Search", "summary": "epsilon query"},
        ],
        "messages": [
            {"dir": "in", "peer": "A", "kind": "NOTE", "text": "first message"},
            {"dir": "out", "peer": "B", "kind": "REQUEST", "text": "second message"},
            {"dir": "in", "peer": "C", "kind": "DONE", "text": "third message"},
            {"dir": "out", "peer": "D", "kind": "NOTE", "text": "fourth message"},
            {"dir": "in", "peer": "E", "kind": "NOTE", "text": "fifth message"},
        ],
    },
}

TOOLS = ["tool Read alpha file", "tool Write beta file", "tool Bash gamma command",
         "tool Edit delta file", "tool Search epsilon query"]
MESSAGES = ["msg ← ? A NOTE first message", "msg → ? B REQUEST second message",
            "msg ← ? C DONE third message", "msg → ? D NOTE fourth message",
            "msg ← ? E NOTE fifth message"]
OMITTED = object()


def render(session=SESSION, expanded=False, width=1000):
    args = [session, {"name": "team"}, 100, expanded, False]
    if width is not OMITTED:
        args.append(width)
    return Elements(call_js("focus.js", "focus", *args)).found


def matching(elements, name, parent=None):
    return sorted((el for el in elements if name in classes(el) and
                   (parent is None or parent["start"] < el["start"] < parent["start"] + len(parent["markup"]))),
                  key=lambda el: el["start"])


def split_parts(elements):
    splits = matching(elements, "split")
    assert len(splits) == 1
    left = matching(elements, "split-l", splits[0])
    right = matching(elements, "split-r", splits[0])
    assert len(left) == len(right) == 1
    return splits[0], left[0], right[0]


def detail_texts(elements, parent):
    rows = matching(elements, "row", parent)
    assert all("detail" in classes(row) for row in rows)
    return [row["text"] for row in rows]


NEWEST_TOOLS = ["tool Search epsilon query", "tool Edit delta file", "tool Bash gamma command",
                "tool Write beta file", "tool Read alpha file"]
HEADS = ["effort", "ctx", "$1.25", "cache", "tools", "turns", "mail", "flags"]


def recent(tools, messages):
    """SESSION with only its first tools and messages."""
    return {**SESSION, "recent": {"tools": SESSION["recent"]["tools"][:tools],
                                  "messages": SESSION["recent"]["messages"][:messages]}}


@integration_only
@needs_node
@pytest.mark.parametrize(("width", "session", "expanded", "data_rows", "right", "left_heads", "right_lacks"), [
    (1000, SESSION, False, "8", NEWEST_TOOLS[:4] + MESSAGES[:4], HEADS, ("alpha file", "fifth message")),
    (684, SESSION, False, "8", NEWEST_TOOLS[:4] + MESSAGES[:4], HEADS, ("alpha file", "fifth message")),
    (1000, recent(2, 5), False, "8", ["tool Write beta file", "tool Read alpha file"] + MESSAGES, None, ()),
    (1000, recent(5, 1), False, "8", NEWEST_TOOLS + MESSAGES[:1], None, ()),
    (1000, SESSION, True, "10", NEWEST_TOOLS + MESSAGES, None, ()),
    (1000, {"name": "Empty"}, False, "8", ["nothing recent"], None, ()),
], ids=["collapsed, balanced", "threshold wide", "collapsed, 2 tools", "collapsed, 1 message", "expanded", "nothing recent"])
def test_wide(width, session, expanded, data_rows, right, left_heads, right_lacks):
    """From 684 px (the cases use 1000 and 684) the focus box splits: its rows on the left, the recent tools and
    messages on the right; a collapsed box gives one kind's unused rows to the other."""
    elements = render(session, expanded=expanded, width=width)
    split, left, right_part = split_parts(elements)
    assert split["attrs"]["data-rows"] == data_rows
    assert detail_texts(elements, right_part) == right
    if left_heads:
        assert [row["text"].split()[0] for row in matching(elements, "row", left)] == left_heads
    for text in right_lacks:
        assert text not in right_part["text"]


@integration_only
@needs_node
@pytest.mark.parametrize(("width", "expanded", "heads", "details"), [
    (500, False, HEADS, []),
    (683, False, HEADS, []),
    (OMITTED, False, HEADS, []),
    (None, False, HEADS, []),
    (0, False, HEADS, []),
    (500, True, HEADS[:-1] + ["tool"] * 5 + ["msg"] * 5 + ["flags"], TOOLS + MESSAGES),
    (OMITTED, True, HEADS[:-1] + ["tool"] * 5 + ["msg"] * 5 + ["flags"], TOOLS + MESSAGES),
], ids=["500", "threshold narrow", "omitted", "null", "zero", "500 expanded", "omitted expanded"])
def test_narrow(width, expanded, heads, details):
    """Narrow, or with no width, one column: collapsed shows no detail; expanded puts the tools then the messages
    before the flags row."""
    elements = render(expanded=expanded, width=width)
    assert matching(elements, "split") == []
    rows = matching(elements, "row")
    assert [row["text"].split()[0] for row in rows] == heads
    if details:
        assert [row["text"] for row in rows[7:-1]] == details
        assert all("detail" in classes(row) for row in rows[7:-1])
    else:
        assert matching(elements, "detail") == []

