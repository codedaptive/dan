import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'share'))


@pytest.mark.parametrize('text, expected', [
    ('\x1b[31mred\x1b[0m\n  plain ', 'red\n  plain '),
    ('a\x1b[?25lb\x1b[12;3 q c\x1b[m!', 'ab c!'),
    ('plain\n\x1b]not CSI\x07', 'plain\n\x1b]not CSI\x07'),
], ids=['colours-whitespace', 'csi-parameters-intermediates', 'non-csi'])
def test_vitest_strip_colour_removes_only_csi(text, expected):
    from lane_strip_colour import lane_strip_colour
    assert lane_strip_colour(text) == expected


@pytest.mark.parametrize('text, expected', [
    ('\x1b[38:5:196mX\x1b[0m', 'X'),
    ('before\x1b[>4;2mafter', 'beforeafter'),
], ids=['colon-parameters', 'private-parameters'])
def test_vitest_ecma48_parameter_bytes(text, expected):
    from lane_strip_colour import lane_strip_colour
    assert lane_strip_colour(text) == expected
