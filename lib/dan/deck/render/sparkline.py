"""A sparkline of counts, one glyph per count."""
from ._num import _num

SPARK = "▁▂▃▄▅▆▇█"


def sparkline(counts: list) -> str:
    """One glyph per count, scaled to the largest; zero and non-numbers are dots."""
    nums = [_num(n) or 0 for n in counts]
    top = max(nums, default=0)
    return "".join("·" if n <= 0 else SPARK[min(7, int(n / top * 7.999))] for n in nums)
