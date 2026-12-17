# codechi:test rit
"""A snapshot without broadcast fields shows no ring at any cursor position."""
import pytest

from dan.deck.render.render import render
from dan.testing.deck import BUDGET_WIDTHS, render_snapshot, row_text


@pytest.mark.parametrize("width", sorted({30, *BUDGET_WIDTHS}))
@pytest.mark.parametrize("cursor", range(4))
def test_no_broadcast_ring(width, cursor):
    rows = render(render_snapshot(), width, cursor=cursor)
    assert all("◎" not in row_text(row) for row in rows)
