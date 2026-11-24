"""Tests for team free-space rounding."""
from unittest.mock import patch

import pytest

from codeteam2.deck.collect._team_row import _free_gb


@pytest.mark.parametrize("value,expected", [(123.456789, 123.46), (0.004, 0.0), (None, None)])
def test_free_gb(value, expected, tmp_path):
    with patch("codeteam2.deck.collect._team_row.disk_free_gib", return_value=value) as disk_free:
        assert _free_gb(tmp_path) == expected
    disk_free.assert_called_once_with(tmp_path)
