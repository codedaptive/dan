import pytest


@pytest.mark.parametrize("inputs,inputs_tests,moved,moved_tests,expected", [
    (["app/own.py"], [], ["app/own.py"], [], True),
    (["app/own.py"], ["app/test_own.py"], ["app/test_own.py"], [], True),
    (["app/test_own.py"], [], ["app/zone.py"], ["app/test_own.py"], True),
    (["app/own.py"], ["app/test_own.py"], ["app/zone.py"], ["app/test_own.py"], True),
    (["app/own.py"], ["app/test_own.py"], ["web/zone.py"], ["web/test_zone.py"], False),
    (["app/own.py"], ["app/test_own.py"], [], [], False),
], ids=["shared-file", "moved-test", "changed-test", "shared-test", "disjoint", "nothing-moved"])
def test_move_meets_inputs(inputs, inputs_tests, moved, moved_tests, expected):
    from dan.landing.folders.move_meets_inputs import move_meets_inputs

    assert move_meets_inputs(inputs, inputs_tests, moved, moved_tests) is expected
