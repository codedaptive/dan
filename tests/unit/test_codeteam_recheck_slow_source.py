# codechi:test zut
from dan.review.recheck import recheck_slow_source


def test_single_row_without_a_landed_record():
    row = {"wo": "w1", "M": "abcdefghijk"}
    assert recheck_slow_source(row, lambda wo: None) == (
        "w1 recheck at M abcdefghij", {"wo": "w1", "zone": None, "stage": 5, "commit": "abcdefghijk"})
