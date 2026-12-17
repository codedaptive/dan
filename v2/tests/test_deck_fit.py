# codechi:test rit
"""Required fields stay whole and optional fields appear whole or disappear."""
import math
import re

import pytest

from dan.deck.render._build_box import _build_box
from dan.deck.render._focus import _focus
from dan.deck.render._header import _header
from dan.deck.render._left import _left
from dan.deck.render._messages import _messages
from dan.testing.deck import (
    BUDGET_WIDTHS, NOW, STRESS_HOLDS, STRESS_TEAM, box_bodies, coral_box, hhmm, row_text, stress_name, stress_snapshot
)

DAY = "23h59m"
STRESS_BADGES = {1: "child done", 2: "blocked", 3: "held 123", 4: "typing", 5: "api error", 6: f"✉123 {DAY}",
                 7: f"exit {DAY}", 8: f"prompt {DAY}"}
STRESS_STATE = {1: "■ blocked", 2: "■ blocked", 3: "● working", 4: "● working", 5: "○ idle", 6: "● working",
                7: "○ idle", 8: "● working"}


@pytest.fixture(scope="module")
def stress():
    return stress_snapshot()


@pytest.fixture(scope="module", params=BUDGET_WIDTHS)
def left(stress, request):
    width = request.param
    team = stress["teams"][0]
    rows = _left(stress["teams"], team, team["sessions"][0], NOW, width if width < 120 else width - 54,
                 width >= 180, False, None)
    return tuple(map(row_text, rows))


@pytest.fixture(scope="module", params=[53, 80])
def dock_width(request):
    """The six screen widths have only two distinct dock widths."""
    return request.param


@pytest.fixture(scope="module")
def builds(stress, dock_width):
    rows = _build_box(stress["builds"], dock_width, False)
    return box_bodies(list(map(row_text, rows)), "BUILDS")


def test_every_session_row_keeps_its_badge_age_context_and_cost_whole(left):
    for n, badge in STRESS_BADGES.items():
        prefix = stress_name(n)[:11]
        pattern = re.compile(rf"│ [▸ ][●◐○✓·■?] {re.escape(prefix)}[^│]*")
        found, = [m.group() for text in left if (m := pattern.search(text))]
        for fact in (DAY, "100%", "$123.45", badge):
            assert fact in found


def test_a_running_job_keeps_pid_gone_and_its_timer_and_its_optional_fields_whole_or_absent(builds):
    running = [b for b in builds if b.startswith("● ")]
    assert len(running) == 2
    gone, = [b for b in running if "pid gone" in b]
    assert "23h59" in gone
    for body in running:
        assert not body.endswith("…")
        if "cost" in body:
            assert re.search(r"cost \d+\.\d(\s|$)", body)


def test_a_queued_job_keeps_its_position_hold_and_wait_and_its_optional_fields_whole_or_absent(builds):
    start = rf"start ({re.escape(hhmm(NOW + 1800))}|\?)(\s|$)"
    for n in range(10, 22):
        body, = [b for b in builds if b.startswith(f"#{n} ")]
        if hold := STRESS_HOLDS[n % 4]:
            assert f"held {hold}" in body
        assert f"wait {DAY}" in body
        assert not body.endswith("…")
        if "start" in body:
            assert re.search(start, body)


def test_the_waits_row_keeps_med_and_max_whole(builds):
    waits = [b for b in builds if b.startswith("waits")]
    assert waits == [f"waits 24h · full · 123 · med {DAY} · max {DAY}"]


@pytest.mark.parametrize("n,state", STRESS_STATE.items())
def test_the_focus_caption_keeps_the_state_word_and_age_for_every_cursor(stress, dock_width, n, state):
    team = stress["teams"][0]
    box, closed = coral_box(_focus(team["sessions"][n - 1], team, NOW, dock_width, False, math.inf, False))
    assert closed and f"{state} {DAY}" in box[0]
    if n == 1:
        effort, = [line for line in box if "effort" in line]
        assert "effort ▮▮▮▮▯ xhigh" in effort and "role designer" in effort
        assert "…" not in effort


def test_the_team_box_caption_keeps_the_loop_age(left):
    for age in (DAY, "5s"):
        assert any(f"● up · loop {age}" in text for text in left)


def test_the_log_caption_keeps_held(stress, dock_width):
    rows = _messages(stress["teams"][0], dock_width, None)
    assert "↓123 held 123 queued 123 bcast 123" in row_text(rows[0])


def test_a_halted_row_keeps_its_state_loop_and_mail_whole(left):
    bodies = box_bodies(left, "halted")
    for parts in (("halted", f"loop off {DAY}", "✉ 123 waiting"),
                  ("down", "loop off never started", "✉ 456 waiting")):
        body, = [b for b in bodies if all(p in b for p in parts)]
        assert re.search(".*".join(map(re.escape, parts)), body)


def test_the_header_keeps_its_counts_whole_and_drops_the_clock_and_lanes_whole(stress):
    # With a team filter the required fields alone take 90 cells.
    cases = [(width, None) for width in BUDGET_WIDTHS] + [(width, STRESS_TEAM) for width in BUDGET_WIDTHS[1:]]
    for width, team_filter in cases:
        teams = [t for t in stress["teams"] if not team_filter or t["name"] == team_filter]
        header = row_text(_header(stress, teams, stress["alerts"], width, team_filter)[0])
        required = ["1 UP", "0 HALTED", f"team {team_filter}"] if team_filter else ["2 UP", "2 HALTED"]
        for fact in ("CODETEAM DECK", "▲ 123 ALERTS", "123 source errors", *required):
            assert fact in header, (width, header)
        assert "…" not in header
