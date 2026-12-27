# codechi:test zut
from dan.fakes.terminals import FakeTerminals


def test_stop():
    terminals = FakeTerminals()
    stream = terminals.events()
    address = terminals.run("seat", "/tmp", ["agent"]).address
    terminals.stop()

    assert terminals.list() == []
    assert terminals.get(address).state == "finished"
    assert terminals.get(address).reason == "lost"
    assert stream.ended is True
    assert [event.type for event in stream.take()] == ["created"]
    assert stream.take() == []
