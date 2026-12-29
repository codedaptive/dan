# codechi:test zit
"""The same delivery and history rules hold on disk and in memory."""
from datetime import datetime

import pytest

from dan.model.errors import MailError
from dan.model.mail import FLAG_NO_WAKE
from dan.ports.mailstore import MailStore


def _add(mail: MailStore, target="a", kind="note", sender="Orc", **options):
    return mail.add("team", sender, kind, "All", target, "hi\n  there", **options)


def _ids(rows):
    return [m["id"] for m in rows]


def test_queue_and_log(mailbox):
    mail, log = mailbox
    mid = _add(mail, ride=True, flags=2)
    row = mail.get(mid)
    assert datetime.fromisoformat(row["ts"]).tzinfo
    assert row == {"id": mid, "ts": row["ts"], "channel": "team", "sender": "Orc", "recipient": "All", "kind": "NOTE",
                       "target": "a", "body": "hi\n  there", "ride": 1, "flags": 2, "attempts": 0, "state": "queued",
                       "delivered_at": None, "note": None}
    row["state"] = "delivered"
    runtime = _add(mail, kind="runtime")
    assert _ids(mail.pending()) == [mid, runtime]
    assert log()[16:] == f" | #{mid} | Orc | NOTE All | hi there\n"


@pytest.mark.parametrize(
    "first_options, second_options, second_body, duplicate",
    [
        ({}, {}, "first", False),
        ({"key": None}, {"key": None}, "first", False),
        ({"key": "order-1"}, {"key": "order-1"}, "first", True),
        ({"key": "order-1"}, {"key": "order-1"}, "changed", True),
        ({"key": "order-1"}, {"key": "order-2"}, "changed", False),
    ],
    ids=["omitted", "none", "same-key", "changed-retry", "different-keys"],
)
def test_add_idempotency(mailbox, first_options, second_options, second_body, duplicate):
    mail, log = mailbox
    first = mail.add("team", "Orc", "note", "All", "a", "first", **first_options)
    second = mail.add("team", "Orc", "note", "All", "a", second_body, **second_options)
    assert (first == second) is duplicate
    assert [(row["id"], row["body"]) for row in mail.pending()] == (
        [(first, "first")] if duplicate else [(first, "first"), (second, second_body)]
    )
    assert [line[16:] for line in log().splitlines()] == (
        [f" | #{first} | Orc | NOTE All | first"] if duplicate else
        [f" | #{first} | Orc | NOTE All | first", f" | #{second} | Orc | NOTE All | {second_body}"]
    )


def test_mark_guard(mail):
    mid = _add(mail, flags=2)
    assert mail.mark(mid, "delivered", "sent", flags=1, only_from="queued")
    delivered = mail.get(mid)
    assert delivered["flags"] == 3 and delivered["attempts"] == 1 and delivered["delivered_at"]
    assert not mail.mark(mid, "held", only_from="queued")
    assert mail.get(mid) == delivered
    assert mail.mark(mid, "queued", only_from="delivered")
    assert mail.get(mid) == {**delivered, "state": "queued", "note": None}
    assert mail.get(999) is None and not mail.mark(999, "held")


def test_hold_settle_release(mail):
    first, second, third, other, last = [_add(mail, t) for t in ("a", "a", "a", "b", "a")]
    for mid in (first, second, third, other):
        mail.mark(mid, "held", "refused")
    assert _ids(mail.pending("a")) == [last]
    assert _ids(mail.pending("a", held=True)) == [first, second, third, last]
    assert mail.settle_held("a", [third, other, first, first, last, 999], "ran") == [first, third]
    row = mail.get(first)
    assert row["attempts"] == 1 and row["delivered_at"] and row["note"] == "ran"
    assert mail.release("a", "retry") == [second]
    assert mail.get(second)["note"] == "retry" and mail.get(second)["attempts"] == 1
    assert mail.counts() == {"a": {"delivered": 2, "queued": 2}, "b": {"held": 1}}


def test_drop(mail):
    a, b, c, d = [_add(mail) for _ in range(4)]
    mail.mark(b, "held")
    mail.mark(c, "delivered")
    mail.mark(d, "delivered")
    assert mail.drop([a, a, b, c, d, 99], "end", [c]) == {
        a: "dropped", b: "dropped", c: "dropped", 99: "not dropped: no such message",
        d: "not dropped: delivered and its turn has run (the session has it)"}
    assert mail.drop([a], "again") == {a: "not dropped: already dropped"}
    assert mail.get(a)["note"] == "end" and mail.get(a)["attempts"] == 0
    assert not mail.mark(a, "delivered", only_from="queued")


def test_history(mail):
    one = _add(mail, "ä")
    two = _add(mail, "b", sender="Ä")
    three = _add(mail, "Ä")
    _add(mail, "ä", kind="runtime")
    assert _ids(mail.recent("ä")) == [one, two]
    assert _ids(mail.recent(limit=2)) == [two, three]
    assert mail.recent(limit=0) == []
    assert _ids(mail.after(one)) == [two, three]


def test_invalid_flags(mail):
    with pytest.raises(MailError):
        _add(mail, flags=1 << 63)
    assert mail.counts() == {}
    mid = _add(mail)
    with pytest.raises(MailError):
        mail.mark(mid, "delivered", flags=1 << 63)
    assert mail.get(mid)["state"] == "queued"


@pytest.mark.parametrize("state,note,flags", [
    ("queued", "broadcast", FLAG_NO_WAKE), ("queued", "other", 0),
    ("held", "broadcast", 0), ("delivered", "broadcast", 0),
])
def test_migrate_broadcast(legacy_store, state, note, flags):
    mail, mid = legacy_store
    assert mail.get(mid)["ride"] == 0 and mail.get(mid)["flags"] == flags


def test_deck_and_status(mail):
    assert mail.latest_id() == 0
    waiting, held, done = [_add(mail) for _ in range(3)]
    mail.mark(held, "held")
    mail.mark(done, "delivered")
    last = _add(mail, kind="runtime")
    assert mail.latest_id() == last
    assert mail.delivery_parties(done) == {"sender": "Orc", "recipient": "All", "target": "a", "ride": 0}
    assert mail.delivery_parties(last + 1) is None
    assert mail.previews(2, 3) == [
        {"id": mid, "ts": mail.get(mid)["ts"], "sender": "Orc", "kind": "NOTE", "recipient": "All",
         "target": "a", "body": "hi\n"} for mid in (done, held)]
    assert mail.previews(0, 400) == []
    assert _ids(mail.delivery_window("9999")) == [waiting, held]
    assert _ids(mail.delivery_window("1900")) == [waiting, held, done]
    assert mail.delivery_window("1900")[-1] == {
        key: mail.get(done)[key] for key in ("id", "ts", "state", "delivered_at")}
    assert mail.traffic() == [{key: mail.get(mid)[key] for key in ("ts", "sender", "target", "kind")}
                              for mid in (waiting, held, done, last)]


def test_read_only(read_only):
    mail, mid = read_only
    assert mail.latest_id() == mid and mail.get(mid)["body"] == "kept"
    with pytest.raises(MailError):
        _add(mail)
    assert mail.latest_id() == mid
