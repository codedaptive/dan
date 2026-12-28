# codechi:test zit
import pytest

from dan.model.herdr_app_error import HerdrAppError


@pytest.mark.parametrize("state,expected", [
    ("installed", True), ("missing", False), ("hung", False), ("app-error", True), ("window-error", True),
])
def test_available(herdr_app, state, expected):
    app, _ = herdr_app(state)
    assert app.available() is expected


@pytest.mark.parametrize("space_id,names,expected", [
    ("space-1", ["Workspace"], {"space-1": "Workspace"}),
    ("space-1", ["First", "Last"], {"space-1": "Last"}),
    ("7", ["true"], {"7": "true"}),
])
def test_name_space(herdr_app, space_id, names, expected):
    app, read = herdr_app("installed")
    for name in names:
        app.name_space(space_id, name)
    assert read() == (expected, {})


@pytest.mark.parametrize("tab_id,names,expected", [
    ("tab-1", ["Terminal"], {"tab-1": "Terminal"}),
    ("tab-1", ["First", "Last"], {"tab-1": "Last"}),
    ("7", ["true"], {"7": "true"}),
])
def test_name_tab(herdr_app, tab_id, names, expected):
    app, read = herdr_app("installed")
    for name in names:
        app.name_tab("space-1", tab_id, name)
    assert read() == ({}, expected)


@pytest.mark.parametrize("method,args", [
    ("name_space", ("space-1", "Workspace")),
    ("name_tab", ("space-1", "tab-1", "Terminal")),
])
@pytest.mark.parametrize("state", ["app-error", "window-error", "missing", "hung"])
def test_failure(herdr_app, method, args, state):
    app, read = herdr_app(state)
    with pytest.raises(HerdrAppError) as caught:
        getattr(app, method)(*args)
    if state == "app-error":
        assert str(caught.value) == "window unavailable"
    if state == "window-error":
        assert str(caught.value).endswith("window unavailable")
    assert read() == ({}, {})
