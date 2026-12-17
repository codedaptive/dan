# codechi:test zut
import pytest

from dan.review.batches import ready_batch


@pytest.mark.parametrize("items, expected", [
    ([('a', {'review': 'land', 'integration': 'owed'}),
      ('held', {'review': 'land', 'hold': True}), ('pending', {'review': 'pending'}),
      ('b', {'review': 'land'}), ('c', {'review': 'land'})], ('b', [])),
    ([('b', {'review': 'land', 'integration': 'owed'}),
      ('held', {'review': 'land', 'hold': True, 'integration': 'owed'}),
      ('pending', {'review': 'pending', 'integration': 'owed'}),
      ('a', {'review': 'land', 'integration': 'owed'})], (None, ['b', 'a'])),
    ([('x', {'review': 'pending'}), ('y', {'review': 'land', 'hold': True})], (None, [])),
    ([('a', {'review': 'land', 'integration': 'passed'})], ('a', [])),
], ids=['first-unowed', 'owed-order', 'none-ready', 'exact-owed-marker'])
def test_ready_batch(items, expected):
    assert ready_batch(items) == expected
