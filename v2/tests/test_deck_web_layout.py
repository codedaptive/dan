"""The web deck's agent rows and wide panels, rendered through Node: one tags cell per agent row (D477), the
focus and BUILDS splits (D487). Layout itself (scrolling columns, track widths) is not tested here: a check of the
stylesheet's declarations is not a test (zone-tests; D498), and D477's and D487's browser runs are in v2/RESULTS.md."""
import re

import pytest

from conftest import integration_only
from deck_support import BASE_UI, Elements, call_js, classes, needs_node, snapshot, two_queue_builds


def has_token(text, fact):
    """fact in text as a whole token: no letter or digit right before or after it, so "1 running" does not pass on
    "11 running" (D532; Orc-Codeteam-jj #4564)."""
    return re.search(rf"(?<![0-9A-Za-z]){re.escape(fact)}(?![0-9A-Za-z])", text) is not None


def render_agents(sessions, scope="session", cursor=0, teams=None):
    """agents() over one vis entry per session, in team teams[i] (all in "team" when teams is None)."""
    vis = [{"id": f"team/{i}", "team": {"name": teams[i] if teams else "team"}, "session": session}
           for i, session in enumerate(sessions)]
    return Elements(call_js("agents.js", "agents", vis, 100, cursor, scope, False, False)).found


def agent_rows(elements):
    return sorted((el for el in elements if "arow" in classes(el)), key=lambda el: el["start"])


def label(row, elements):
    """An agent row's description, without its number."""
    return next(el for el in children(elements, row) if "label" in classes(el))["text"].split(": ", 1)[1]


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
@pytest.mark.parametrize(("sessions", "has_tags"), [
    ([{"name": "first", "agents": [{"description": "clean"}, {"description": "flagged", "flags": {flag: True}}]}],
     True) for flag in ("stalled", "waiting_on_finished_child", "orphan")
] + [
    ([{"name": "shown", "agents": [{"description": "clean"}]},
      {"name": "hidden", "agents": [{"description": "flagged", "flags": {"orphan": True}}]}], False),
], ids=["stalled", "waiting_on_finished_child", "orphan", "flag on an unshown session"])
def test_agents_section_has_tags_when_a_shown_agent_has_a_flag(sessions, has_tags):
    elements = render_agents(sessions)
    section = next(el for el in elements if el["tag"] == "section" and "agents" in classes(el))
    assert ("has-tags" in classes(section)) is has_tags


@integration_only
@needs_node
def test_all_agents_rows_end_with_owner_after_tags():
    elements = render_agents([
        {"name": "first", "agents": [{"description": "clean", "started": 10}]},
        {"name": "second", "agents": [{"description": "flagged", "started": 20,
                                        "flags": {"orphan": True}}]},
    ], scope="all")
    rows = sorted((el for el in elements if "arow" in classes(el)), key=lambda el: el["start"])
    assert len(rows) == 2
    for row, owner in zip(rows, ("first", "second")):
        cells = children(elements, row)
        assert "owner" in classes(cells[-1])
        assert cells[-1]["text"] == owner
        assert "tags" in classes(cells[-2]), row["markup"]


@integration_only
@needs_node
@pytest.mark.parametrize(("agents", "shown", "done"), [
    ([{"description": "done late", "started": 10, "last_write": 95, "finished": True},
      {"description": "runs early", "started": 20, "last_write": 90},
      {"description": "done early", "started": 30, "last_write": 35, "finished": True},
      {"description": "runs late", "started": 40, "last_write": 90, "flags": {"stalled": True}}],
     ["running · 2", "runs early", "runs late", "finished · 2", "done late", "done early"],
     [False, False, True, True]),
    ([{"description": "one", "started": 10, "last_write": 20},
      {"description": "two", "started": 30, "last_write": 40}], ["one", "two"], [False, False]),
    ([{"description": "one", "started": 10, "last_write": 20, "finished": True},
      {"description": "two", "started": 30, "last_write": 40, "finished": True}], ["two", "one"], [True, True]),
], ids=["both groups", "running alone", "finished alone"])
def test_running_agents_come_first_in_start_order_then_the_last_finished_first(agents, shown, done):
    """shown: the label rows' text and the agent rows' descriptions, in order; a group alone has no label row."""
    elements = render_agents([{"name": "first", "agents": agents}])
    ordered = sorted((el for el in elements if {"arow", "agroup"} & set(classes(el))), key=lambda el: el["start"])
    assert [el["text"] if "agroup" in classes(el) else label(el, elements) for el in ordered] == shown
    assert ["done" in classes(row) for row in agent_rows(elements)] == done
    assert [row["text"].split(": ")[0][-1] for row in agent_rows(elements)] == ["1", "2", "3", "4"][:len(done)]


def lane_left(row, elements):
    """The left edge, in percent, of an agent row's swimlane bar (its style's left:)."""
    lane = next(el for el in children(elements, row) if "lane" in classes(el))
    bar = next(el for el in elements if el["tag"] == "i" and lane["start"] < el["start"] < lane["start"] + len(lane["markup"]))
    return float(bar["attrs"]["style"].split("left:")[1].split("%")[0])


@integration_only
@needs_node
def test_the_time_axis_starts_no_earlier_than_six_hours_ago():
    # An agent resumed after days keeps its first start (moot's 74 h on 11-16): the axis must not stretch back to it.
    now = 100_000
    vis = [{"id": "team/0", "team": {"name": "team"}, "session": {"name": "first", "agents": [
        {"description": "resumed", "started": 0, "last_write": 99_000, "finished": True},
        {"description": "an hour old", "started": now - 3600, "last_write": 99_000},
    ]}}]
    elements = Elements(call_js("agents.js", "agents", vis, now, 0, "session", False, False)).found
    lefts = {label(row, elements): lane_left(row, elements) for row in agent_rows(elements)}
    # Six hours of axis: a start one hour ago sits five sixths along, and the older start at the left edge.
    assert lefts == {"resumed": 0.0, "an hour old": 83.33}


@integration_only
@needs_node
def test_finished_agents_show_for_three_hours_and_running_ones_stay():
    # Bob, 2026-11-16: "I was trying to make the list shorter ... try 3 hours".
    now = 100_000
    vis = [{"id": "team/0", "team": {"name": "team"}, "session": {"name": "first", "agents": [
        {"description": "finished 3 h 1 m ago", "started": 80_000, "last_write": now - 10_860, "finished": True},
        {"description": "finished 2 h 59 m ago", "started": 80_000, "last_write": now - 10_740, "finished": True},
        {"description": "silent 5 h, running", "started": 80_000, "last_write": now - 18_000},
    ]}}]
    elements = Elements(call_js("agents.js", "agents", vis, now, 0, "session", False, False)).found
    assert [label(row, elements) for row in agent_rows(elements)] == ["silent 5 h, running", "finished 2 h 59 m ago"]
    head = next(el for el in elements if "ahead" in classes(el))
    assert has_token(head["text"], "1 running · 2 total")


@integration_only
@needs_node
@pytest.mark.parametrize(("scope", "cursor", "shown", "owners", "heading"), [
    ("team", 0, [("plan", "orc-a"), ("port", "lane-a")], True, "team alpha"),
    ("team", 1, [("review", "kong-b")], True, "team beta"),
    ("all", 0, [("plan", "orc-a"), ("review", "kong-b"), ("port", "lane-a")], True, None),
    ("session", 2, [("port", None)], False, None),
], ids=["team of cursor 0", "team of cursor 1", "all", "session"])
def test_scope_picks_the_sessions_whose_agents_show(scope, cursor, shown, owners, heading):
    """The team scope shows every session of the cursor's team; team and all end each row with its owner."""
    sessions = [
        {"name": "orc-a", "agents": [{"description": "plan", "started": 10}]},
        {"name": "kong-b", "agents": [{"description": "review", "started": 20}]},
        {"name": "lane-a", "agents": [{"description": "port", "started": 30}]},
    ]
    elements = render_agents(sessions, scope=scope, cursor=cursor, teams=["alpha", "beta", "alpha"])
    rows = agent_rows(elements)
    assert [label(row, elements) for row in rows] == [text for text, _ in shown]
    if owners:
        assert [children(elements, row)[-1]["text"] for row in rows] == [owner for _, owner in shown]
    section = next(el for el in elements if el["tag"] == "section")
    assert ("owners" in classes(section)) is owners
    if heading:
        assert heading in section["text"]


BUILDS_SNAPSHOT = {
    "queues": [{
        "label": "codeteam",
        "runner": {"state": "live", "used": 2, "budget": 4, "swap": 0.25},
        "classes": [{
            "class": "dev", "ceiling": 4,
            "running": [
                {"team": "alpha", "session": "short", "running_s": 30},
                {"team": "alpha", "session": "long", "running_s": 90},
            ],
            "queued": [
                {"position": 1, "team": "alpha", "session": "one"},
                {"position": 2, "team": "alpha", "session": "two"},
                {"position": 3, "team": "alpha", "session": "three"},
                {"position": 4, "team": "alpha", "session": "four"},
            ],
            "waits": {"n": 2, "window_h": 24, "median_s": 60, "max_s": 120},
        }],
    }],
    "warms": [{"state": "held", "elapsed_s": 60, "worktree": "wt"}],
}


def split_parts(markup):
    elements = Elements(markup).found
    splits = [el for el in elements if "split" in classes(el)]
    assert len(splits) == 1
    split = splits[0]
    parts = {name: [el for el in elements if name in classes(el)
                    and split["start"] < el["start"] < split["start"] + len(split["markup"])]
             for name in ("split-l", "split-r")}
    assert all(len(part) == 1 for part in parts.values())
    return split, parts["split-l"][0], parts["split-r"][0]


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


@integration_only
@needs_node
@pytest.mark.parametrize("width", [820, 1000])
def test_wide_builds_puts_queued_jobs_right_and_the_rest_left(width):
    split, left, right = split_parts(call_js("builds.js", "builds", BUILDS_SNAPSHOT, False, width))
    left_rows = [el["text"] for el in Elements(left["markup"]).found if "row" in classes(el)]
    right_rows = [el["text"] for el in Elements(right["markup"]).found if "row" in classes(el)]
    assert not [text for text in left_rows if text.startswith("#")]
    assert [text.split()[0] for text in right_rows if text.startswith("#")] == ["#1", "#2", "#3", "#4"]
    assert len(right_rows) == 5
    running = [text for text in left_rows if text.startswith("●")]
    assert len(running) == 2
    assert "long" in running[0] and "short" in running[1]
    assert any(has_token(text, "2 running") and has_token(text, "4 queued") for text in left_rows)
    assert any("budget" in text for text in left_rows)
    assert any("waits 24h" in text for text in left_rows)
    assert any("warm held" in text for text in left_rows)
    assert not any(text.startswith("●") or "budget" in text or "waits 24h" in text for text in right_rows)
    # Left: strip, counts, budget, chips, two running, waits, warm. Right: four queued.
    assert split["attrs"].get("data-rows") == "9"


@integration_only
@needs_node
@pytest.mark.parametrize("width", [500, 819])
def test_narrow_builds_matches_omitted_width(width):
    """Below the split width BUILDS is the same markup as with no width (the contract is that relation), and both are
    one column holding what the wide test's two columns hold, written from BUILDS_SNAPSHOT: the two running jobs
    longest first, the four queued in order, the counts, budget, waits and warm rows."""
    omitted = call_js("builds.js", "builds", BUILDS_SNAPSHOT, False)
    narrow = call_js("builds.js", "builds", BUILDS_SNAPSHOT, False, width)
    assert narrow == omitted
    for label, markup in (("omitted", omitted), ("narrow", narrow)):
        elements = Elements(markup).found
        assert not [el for el in elements if "split" in classes(el)], label
        rows = [el["text"] for el in elements if "row" in classes(el)]
        running = [text for text in rows if text.startswith("●")]
        assert len(running) == 2 and "long" in running[0] and "short" in running[1], label
        assert [text.split()[0] for text in rows if text.startswith("#")] == ["#1", "#2", "#3", "#4"], label
        assert any(has_token(text, "2 running") and has_token(text, "4 queued") for text in rows), label
        for fact in ("budget", "waits 24h", "warm held"):
            assert any(fact in text for text in rows), (label, fact)


@integration_only
@needs_node
@pytest.mark.parametrize(("snap_builds", "width", "panel", "splits", "queued_right"), [
    (None, 1000, "focus", 1, None),
    (BUILDS_SNAPSHOT, 1000, "builds", 1, ["#1", "#2", "#3", "#4"]),
    (BUILDS_SNAPSHOT, None, "builds", 0, None),
    (None, None, None, 0, None),
], ids=["focus at 1000", "builds at 1000", "builds without width", "page without width"])
def test_render_deck_passes_width_to_focus_and_builds(snap_builds, width, panel, splits, queued_right):
    """splits: the splits inside panel (the whole page when None); queued_right: the job numbers of the right
    column's rows, which are all of its rows."""
    snap = {**snapshot(), "builds": snap_builds} if snap_builds else snapshot()
    ui = {**BASE_UI, "width": width} if width else BASE_UI
    elements = Elements(call_js("deck.js", "renderDeck", snap, ui)).found
    if panel:
        box = next(el for el in elements if el["attrs"].get("data-panel") == panel)
        elements = [el for el in elements if box["start"] < el["start"] < box["start"] + len(box["markup"])]
    assert len([el for el in elements if "split" in classes(el)]) == splits
    if queued_right:
        _, _, right = split_parts(box["markup"])
        rows = [el for el in Elements(right["markup"]).found if "row" in classes(el)]
        assert [row["text"].split()[0] for row in rows if row["text"].startswith("#")] == queued_right
        assert len(rows) == 5
