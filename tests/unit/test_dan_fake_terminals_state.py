import pytest

from dan.fakes.terminals import FakeTerminals


@pytest.mark.parametrize(
    "run_machine,terminal,machine,address",
    [
        pytest.param(None, "t1", None, "t1", id="address"),
        pytest.param("m1", "m1/t1", None, "m1/t1", id="full-address"),
        pytest.param("m1", "seat", "m1", "m1/t1", id="name-and-machine"),
    ],
)
def test_set_screen(run_machine, terminal, machine, address):
    terminals = FakeTerminals(machines={"m1"})
    terminals.run("seat", "/tmp", ["agent"], machine=run_machine)
    terminals.write(address, "old")

    assert terminals.set_screen(terminal, "new\nscreen", machine=machine) is None
    assert terminals.read(address) == "new\nscreen"


@pytest.mark.parametrize(
    "initial,clear,expected",
    [
        pytest.param(False, False, [("t1", "hi\r"), ("t1", "\r")], id="install"),
        pytest.param(False, True, [("t1", "before\r")], id="clear"),
        pytest.param(True, False, [("t1", "hi\r"), ("t1", "\r")], id="replace-constructor-hook"),
    ],
)
def test_set_input(initial, clear, expected):
    old, recorded = [], []
    terminals = FakeTerminals(on_input=(lambda address, text: old.append((address, text))) if initial else None)
    terminals.run("seat", "/tmp", ["agent"])
    terminals.set_input(lambda address, text: recorded.append((address, text)))
    if clear:
        terminals.send("t1", "before")
        terminals.set_input(None)

    terminals.send("t1", "hi")
    terminals.keys("t1", ["enter"])
    assert recorded == expected
    assert old == []


@pytest.mark.parametrize(
    "labels,machine,all_addresses,live_addresses",
    [
        pytest.param(None, None, {"m1/t1", "m1/t2", "t3"}, {"m1/t1"}, id="unfiltered"),
        pytest.param({"team": "a"}, None, {"m1/t1", "m1/t2"}, {"m1/t1"}, id="labels"),
        pytest.param(None, "m1", {"m1/t1", "m1/t2"}, {"m1/t1"}, id="machine"),
    ],
)
def test_list_all(labels, machine, all_addresses, live_addresses):
    terminals = FakeTerminals(machines={"m1"})
    terminals.run("live", "/tmp", ["agent"], labels={"team": "a"}, machine="m1")
    terminals.run("killed", "/tmp", ["agent"], labels={"team": "a"}, machine="m1")
    terminals.run("exited", "/tmp", ["agent"], labels={"team": "b"})
    terminals.run("removed", "/tmp", ["agent"], labels={"team": "a"})
    terminals.kill("m1/t2")
    terminals.exit("t3", 0)
    terminals.kill("t4")
    terminals.rm("t4")

    assert {t.address for t in terminals.list_all(labels=labels, machine=machine)} == all_addresses
    assert {t.address for t in terminals.list(labels=labels, machine=machine)} == live_addresses
