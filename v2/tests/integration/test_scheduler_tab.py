# codechi:test zit
def test_workspace(tab_runtime):
    rt, herdr = tab_runtime()
    ws = rt.workspace()
    assert herdr.tabs(ws)[0]["label"] == "Orc-Dan2x"
