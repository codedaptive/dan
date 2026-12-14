"""The web builds panel with jobs from two labelled queues."""
import pytest

from conftest import integration_only
from dan.testing.deck import two_queue_builds
from deck_support import Elements, call_js, classes, has_token, needs_node, split_parts


@integration_only
@needs_node
@pytest.mark.parametrize("width", [600, 820], ids=["narrow", "wide"])
def test_builds_multiple_queues(width):
    markup = call_js("builds.js", "builds", two_queue_builds(), False, width)
    assert markup, "two nonempty queues must show a builds panel"
    elements = Elements(markup).found
    panel_text = next(el["text"] for el in elements if el["attrs"].get("data-panel") == "builds")
    assert has_token(panel_text, "2 running") and has_token(panel_text, "2 queued")
    assert "4 jobs" in panel_text and "queue ?" not in panel_text
    if width >= 820:
        _, left, right = split_parts(markup)
        columns = [(left["markup"], ("alpha-run", "beta-run")),
                   (right["markup"], ("alpha-wait", "beta-wait"))]
    else:
        columns = [(markup, ("alpha-run", "alpha-wait", "beta-run", "beta-wait"))]
    for column, jobs in columns:
        rows = sorted((el for el in Elements(column).found if "row" in classes(el)), key=lambda el: el["start"])
        texts = [row["text"] for row in rows]
        alpha, beta = texts.index("codeteam"), texts.index("codeteam-jj")
        assert alpha < beta
        for name in jobs:
            at = next(i for i, text in enumerate(texts) if name in text)
            assert (alpha < at < beta) if name.startswith("alpha") else (beta < at)
