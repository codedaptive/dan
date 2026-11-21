"""A held fresh message holds back the queued mail behind it, per session."""
from codeteam2.held_fresh_barrier import held_fresh_barrier


def row(mid, target="a", state="queued", fresh=0):
    return {"id": mid, "target": target, "state": state, "fresh": fresh}


def test_queued_rows_behind_a_held_fresh_row_are_barred():
    rows = [row(1), row(2, state="held", fresh=1), row(3), row(4, fresh=1), row(5, target="b")]
    assert held_fresh_barrier(rows) == {3, 4}


def test_held_unmarked_and_queued_fresh_rows_bar_nothing():
    rows = [row(1, state="held"), row(2), row(3, fresh=1), row(4)]
    assert held_fresh_barrier(rows) == set()


def test_barrier_is_per_session():
    rows = [row(1, target="b", state="held", fresh=1), row(2, target="a"), row(3, target="b")]
    assert held_fresh_barrier(rows) == {3}
