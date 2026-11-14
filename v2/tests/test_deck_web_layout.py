"""Web deck scroll tracks and agent badge columns (D477)."""
import re

import pytest

from test_deck_web_page import Elements, WEB, call_js, classes, integration_only, needs_node


def css_rules(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    pos = 0
    while match := re.search(r"([^{}]+)\{", text[pos:]):
        selector = match.group(1).strip()
        start = pos + match.end()
        depth, end = 1, start
        while depth and end < len(text):
            depth += (text[end] == "{") - (text[end] == "}")
            end += 1
        yield selector, text[start:end - 1]
        pos = end


def css_property(filename, selector, prop, media=None):
    text = (WEB / filename).read_text()
    if media is not None:
        text = next(body for name, body in css_rules(text)
                    if re.sub(r"\s+", " ", name) == media)
    body = next(body for name, body in css_rules(text) if name == selector)
    declarations = (item.split(":", 1) for item in body.split(";") if ":" in item)
    return next((value.strip() for name, value in declarations if name.strip() == prop), None)


def test_session_badge_track_is_fixed_at_least_98px():
    tracks = css_property("panels.css", ".srow", "grid-template-columns")
    last = re.search(r"(?:^|\s)(\d+(?:\.\d+)?)px\s*$", tracks or "")
    assert last is not None, f"last track is not a fixed px length: {tracks!r}"
    assert float(last.group(1)) >= 98


def test_columns_scroll_vertically_on_wide_layout():
    assert css_property("deck.css", ".col", "overflow-y") == "auto"


def test_middle_grid_row_can_shrink():
    value = css_property("deck.css", ".middle", "grid-template-rows")
    assert re.sub(r"\s+", "", value or "") == "minmax(0,1fr)"


def test_stacked_columns_remain_visible():
    assert css_property("deck.css", ".col", "overflow", "@media (max-width: 1100px)") == "visible"


def render_agents(sessions, all_agents=False, cursor=0):
    vis = [{"id": f"team/{i}", "team": {"name": "team"}, "session": session}
           for i, session in enumerate(sessions)]
    return Elements(call_js("agents.js", "agents", vis, 100, cursor, all_agents, False, False)).found


def children(elements, parent):
    inside = [el for el in elements if parent["start"] < el["start"] < parent["start"] + len(parent["markup"])]
    return sorted((el for el in inside if not any(
        other is not el and other["start"] < el["start"] < other["start"] + len(other["markup"])
        for other in inside)), key=lambda el: el["start"])


@integration_only
@needs_node
def test_each_agent_has_one_tags_cell_after_elapsed_including_empty():
    elements = render_agents([{"name": "first", "agents": [
        {"description": "clean", "started": 10, "last_write": 20},
        {"description": "flagged", "started": 30, "last_write": 40,
         "flags": {"stalled": True, "orphan": True}},
    ]}])
    rows = sorted((el for el in elements if "arow" in classes(el)), key=lambda el: el["start"])
    assert len(rows) == 2
    for row in rows:
        cells = children(elements, row)
        tags = [cell for cell in cells if "tags" in classes(cell)]
        assert len(tags) == 1, row["markup"]
        assert tags[0]["tag"] == "span"
        elapsed = next(i for i, cell in enumerate(cells) if "num" in classes(cell) and "c-dim" in classes(cell))
        assert cells[elapsed + 1] is tags[0]
    assert next(cell for cell in children(elements, rows[0]) if "tags" in classes(cell))["text"] == ""
    badge_text = next(cell for cell in children(elements, rows[1]) if "tags" in classes(cell))["text"]
    assert "stalled " in badge_text
    assert "orphan" in badge_text


@integration_only
@needs_node
@pytest.mark.parametrize("flag", ["stalled", "waiting_on_finished_child", "orphan"])
def test_agents_section_has_tags_for_each_shown_flag(flag):
    elements = render_agents([{"name": "first", "agents": [
        {"description": "clean"}, {"description": "flagged", "flags": {flag: True}},
    ]}])
    section = next(el for el in elements if el["tag"] == "section" and "agents" in classes(el))
    assert "has-tags" in classes(section)


@integration_only
@needs_node
def test_agents_section_ignores_flags_on_unshown_sessions():
    elements = render_agents([
        {"name": "shown", "agents": [{"description": "clean"}]},
        {"name": "hidden", "agents": [{"description": "flagged", "flags": {"orphan": True}}]},
    ])
    section = next(el for el in elements if el["tag"] == "section" and "agents" in classes(el))
    assert "has-tags" not in classes(section)


@integration_only
@needs_node
def test_all_agents_rows_end_with_owner_after_tags():
    elements = render_agents([
        {"name": "first", "agents": [{"description": "clean", "started": 10}]},
        {"name": "second", "agents": [{"description": "flagged", "started": 20,
                                        "flags": {"orphan": True}}]},
    ], all_agents=True)
    rows = sorted((el for el in elements if "arow" in classes(el)), key=lambda el: el["start"])
    assert len(rows) == 2
    for row, owner in zip(rows, ("first", "second")):
        cells = children(elements, row)
        assert "owner" in classes(cells[-1])
        assert cells[-1]["text"] == owner
        assert "tags" in classes(cells[-2]), row["markup"]
