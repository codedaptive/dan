# codechi:test zut
from dan.fakes.terminals import FakeTerminals


def test_stop():
    terminals = FakeTerminals()
    stream = terminals.events()
    address = terminals.run("seat", "/tmp", ["agent"]).address
    terminals.stop()

    assert terminals.list() == []
    assert [(term.address, term.state) for term in terminals.list(finished=True)] == [(address, "finished")]
    assert terminals.get(address).state == "finished"
    assert terminals.get(address).reason == "lost"
    assert stream.ended is True
    assert [event.type for event in stream.take()] == ["created"]
    assert stream.take() == []


def test_run_after_kill():
    terminals = FakeTerminals()
    address = terminals.run("seat", "/tmp", ["agent"]).address
    terminals.kill(address)

    term = terminals.run("seat", "/tmp", ["agent"])
    assert (term.name, term.state) == ("seat", "live")
