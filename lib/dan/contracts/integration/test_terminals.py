# codechi:test zit


def test_open_terminals(hc_opener):
    opener, session = hc_opener
    assert opener(session).version().generation == 1
    assert opener("") is None
