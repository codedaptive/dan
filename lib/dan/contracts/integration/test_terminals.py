# codechi:test zit


def test_open_terminals(hc_opener):
    opener, environ = hc_opener
    assert opener(environ).version().generation == 1
    assert opener({}) is None
    assert opener({"HC_SESSION": ""}) is None
