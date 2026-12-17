# codechi:test zut
"""The deck reports page-code failures while its initial placeholder is present."""
import pytest

from deck_support import BROWSER, Elements, JS, WEB, call_js, needs_node


# The command the recovery message tells the reader to run: what the test asserts of that message.
RESTART = "codeteam2 deck --web"
WAITING = "codeteam deck: waiting for the first snapshot…"


def test_index_loads_classic_check_before_main_module():
    elements = Elements((WEB / "index.html").read_text(encoding="utf-8")).found
    scripts = [el for el in elements if el["tag"] == "script"]
    checks = [el for el in scripts if el["attrs"].get("src") == "/js/loadCheck.js"]
    mains = [el for el in scripts if el["attrs"].get("src") == "/js/main.js"]
    assert len(checks) == len(mains) == 1
    assert checks[0]["attrs"].get("type", "").lower() != "module"
    assert mains[0]["attrs"].get("type") == "module"
    assert checks[0]["start"] < mains[0]["start"]


ERROR_LISTENER = [{"type": "error", "capture": True}]
PAGE = "http" + "://127.0.0.1:8770"


@needs_node
@pytest.mark.parametrize(("event", "waiting", "text", "queried"), [
    (None, True, WAITING, None),
    ({"target": {"tagName": "SCRIPT"}}, True, RESTART, True),
    ({"filename": f"{PAGE}/js/teamsRow.js"}, True, RESTART, True),
    ({"target": {"tagName": "LINK"}}, True, WAITING, None),
    ({"filename": f"{PAGE}/other/teamsRow.js"}, True, WAITING, None),
    ({"target": {"tagName": "SCRIPT"}}, False, None, True),
], ids=["no error", "script resource", "page module file", "link resource", "file outside js",
        "script after the placeholder is gone"])
def test_load_check(event, waiting, text, queried):
    """One capturing window error listener; a script or page-module error replaces the placeholder with the
    recovery message naming RESTART (and does not throw once the placeholder is gone); any other error leaves it."""
    source = (JS / "loadCheck.js").read_text(encoding="utf-8")
    result = call_js(BROWSER, "loadCheck", source, event, waiting, WAITING)
    assert result["listeners"] == ERROR_LISTENER
    if text == RESTART:
        assert result["text"] != WAITING and RESTART in result["text"]
    else:
        assert result["text"] == text
    if queried:
        assert "#deck .waiting" in result["selectors"]
