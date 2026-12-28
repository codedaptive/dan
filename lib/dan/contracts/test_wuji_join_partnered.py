# codechi:test rit
import pytest


def test_join_partnered(joined_partnered):
    w, folder, zone_before = joined_partnered
    status = w.status(folder)
    assert (status["base"], status["partners"] or [], status["zone_moved"]) == (zone_before, [], False)


def test_join_partnered_checkout(joined_partnered, checkout_text):
    if checkout_text is None:
        pytest.skip("the memory history has no checkout")
    _, folder, _ = joined_partnered
    files = checkout_text(folder)
    assert (files.get("a/file"), "b/file" in files) == ("request", False)
