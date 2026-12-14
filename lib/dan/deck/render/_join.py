"""Two columns of rows side by side with a one-cell gap."""
from ._c import _c
from ._pad import _pad


def _join(left, right, left_width, right_width):
    return [_pad(left[i] if i < len(left) else [], left_width) + _c(" ")
            + _pad(right[i] if i < len(right) else [], right_width) for i in range(max(len(left), len(right)))]
