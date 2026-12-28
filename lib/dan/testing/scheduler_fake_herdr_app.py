from dan.fakes.herdr_app import FakeHerdrApp
from dan.manifest.tab import Tab
from dan.manifest.tab_label import tab_label


def fake_herdr_app(team, *, available=True, error=None):
    app = FakeHerdrApp(available=available, error=error)
    product = getattr(team, "product", None)
    if product is None:
        return app
    app.spaces[product] = ""
    lanes = {seat.key for seat in getattr(team, "sessions", tuple)() if seat.kind == "lane"}
    app.tabs.update({tab_label(product, tab): "" for tab in {*Tab} | lanes})
    return app
