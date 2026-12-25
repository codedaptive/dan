# codechi:test zut
import pytest

from dan.runtime.declared_main_and_candidates import declared_main_and_candidates


@pytest.mark.parametrize('manifest,expected', [
    pytest.param({'land': {'v55': True}}, {'main'}, id='v55-no-branches'),
    pytest.param({'land': {'v55': True}, 'branches': {'main': 'trunk'}}, {'trunk'}, id='v55-trunk'),
    pytest.param({'land': {'v55': True}, 'branches': {'main': ''}}, {'main'}, id='v55-blank-main'),
    pytest.param({'land': {'v55': False}}, set(), id='v54-no-branches'),
    pytest.param({}, set(), id='no-land-no-branches'),
    pytest.param({'land': {'v55': False}, 'branches': {'main': 'trunk'}}, {'trunk'}, id='v54-trunk'),
    pytest.param({'land': {'v55': False}, 'branches': {'main': ''}}, set(), id='v54-blank-main'),
    pytest.param({'branches': {'candidate': 'candidate'}}, {'candidate'}, id='v54-candidate'),
])
def test_declared_main_and_candidates(manifest, expected):
    assert declared_main_and_candidates(manifest) == expected
