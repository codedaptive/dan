# codechi:test zit
import pytest

from dan.model.herdr_app_error import HerdrAppError
from dan.model.herdr_app_unknown import HerdrAppUnknown


@pytest.mark.parametrize("state,expected", [
    ("installed", True), ("missing", False), ("hung", False), ("app-error", True), ("window-error", True),
])
def test_available(herdr_app, state, expected):
    app, _, _ = herdr_app(state)
    assert app.available() is expected


@pytest.mark.parametrize("names,unknown", [
    (["Workspace"], False),
    (["First", "Last"], False),
    (["true"], False),
    (["Workspace"], True),
])
def test_name_space(herdr_app, names, unknown):
    app, read, ids = herdr_app("installed")
    space_id = ids.space + "-unknown" if unknown else ids.space
    if unknown:
        with pytest.raises(HerdrAppUnknown) as caught:
            app.name_space(space_id, names[0])
        assert isinstance(caught.value, HerdrAppError)
        assert str(caught.value) == f'no space "{space_id}"'
        assert read() == ({}, {})
    else:
        for name in names:
            app.name_space(space_id, name)
        assert read() == ({space_id: names[-1]}, {})


@pytest.mark.parametrize("names,unknown", [
    (["Terminal"], False),
    (["First", "Last"], False),
    (["true"], False),
    (["Terminal"], True),
])
def test_name_tab(herdr_app, names, unknown):
    app, read, ids = herdr_app("installed")
    tab_id = ids.tab + "-unknown" if unknown else ids.tab
    if unknown:
        with pytest.raises(HerdrAppUnknown) as caught:
            app.name_tab(ids.space, tab_id, names[0])
        assert isinstance(caught.value, HerdrAppError)
        assert str(caught.value) == f'no tab "{tab_id}"'
        assert read() == ({}, {})
    else:
        for name in names:
            app.name_tab(ids.space, tab_id, name)
        assert read() == ({}, {tab_id: names[-1]})


@pytest.mark.parametrize("method", ["name_space", "name_tab"])
@pytest.mark.parametrize("state", ["app-error", "window-error", "missing", "hung"])
def test_failure(herdr_app, method, state):
    app, read, ids = herdr_app(state)
    args = (ids.space, "Workspace") if method == "name_space" else (ids.space, ids.tab, "Terminal")
    with pytest.raises(HerdrAppError) as caught:
        getattr(app, method)(*args)
    assert not isinstance(caught.value, HerdrAppUnknown)
    if state == "app-error":
        assert str(caught.value) == "window unavailable"
    if state == "window-error":
        assert str(caught.value).endswith("window unavailable")
    assert read() == ({}, {})
