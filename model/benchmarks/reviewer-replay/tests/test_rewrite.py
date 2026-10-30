"""rr.rewrite.rewrite_paths: the longest prefix wins."""
from rr.rewrite import rewrite_paths


def test_longest_prefix_first():
    mapping = {"/a/": "/x/", "/a/b/": "/y/"}
    assert rewrite_paths("/a/b/c and /a/d", mapping) == "/y/c and /x/d"
