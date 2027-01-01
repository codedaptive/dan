# codechi:test rit
import json
from pathlib import Path

import pytest

from dan.zone.ccjin_exit import NO_VERDICT
from fixtures.zone_buildq_shared_ting_fixture import WrapperSync


@pytest.fixture
def wrapper_sync(tmp_path: Path) -> WrapperSync:
    return WrapperSync(tmp_path)


def test_rit_zone_buildq_shared_sync_once_for_operation_and_root(wrapper_sync: WrapperSync) -> None:
    operation = wrapper_sync.operation()
    assert wrapper_sync.call(operation, wrapper_sync.root) == 0
    assert wrapper_sync.call(operation, wrapper_sync.alias) == 0
    root = str(wrapper_sync.root.resolve())
    assert wrapper_sync.calls() == [("ting", root), ("jin", root), ("jin", root)]


def test_rit_zone_buildq_shared_failed_alias_stays_unavailable(
    wrapper_sync: WrapperSync, capsys: pytest.CaptureFixture[str],
) -> None:
    operation = wrapper_sync.operation()
    wrapper_sync.fail(wrapper_sync.root)
    assert wrapper_sync.call(operation, wrapper_sync.root) == NO_VERDICT
    wrapper_sync.fail()
    assert wrapper_sync.call(operation, wrapper_sync.alias) == NO_VERDICT
    assert wrapper_sync.call(operation, wrapper_sync.root) == NO_VERDICT
    assert wrapper_sync.calls() == [("ting", str(wrapper_sync.root.resolve()))]
    assert "wrapper-result-pass" not in capsys.readouterr().out


def test_rit_zone_buildq_shared_other_root_is_independent(wrapper_sync: WrapperSync) -> None:
    operation = wrapper_sync.operation()
    wrapper_sync.fail(wrapper_sync.root)
    assert wrapper_sync.call(operation, wrapper_sync.alias) == NO_VERDICT
    assert wrapper_sync.call(operation, wrapper_sync.other) == 0
    assert wrapper_sync.call(operation, wrapper_sync.root) == NO_VERDICT
    first, second = str(wrapper_sync.root.resolve()), str(wrapper_sync.other.resolve())
    assert wrapper_sync.calls() == [("ting", first), ("ting", second), ("jin", second)]


def test_rit_zone_buildq_shared_new_operation_retries_repaired_root(wrapper_sync: WrapperSync) -> None:
    operation = wrapper_sync.operation()
    wrapper_sync.fail(wrapper_sync.root)
    assert wrapper_sync.call(operation, wrapper_sync.alias) == NO_VERDICT
    wrapper_sync.fail()
    assert wrapper_sync.call(operation, wrapper_sync.root) == NO_VERDICT
    assert wrapper_sync.call(wrapper_sync.operation(), wrapper_sync.root) == 0
    root = str(wrapper_sync.root.resolve())
    assert wrapper_sync.calls() == [("ting", root), ("ting", root), ("jin", root)]


def test_rit_zone_buildq_shared_bare_wrapper_syncs_before_jin(wrapper_sync: WrapperSync) -> None:
    result = wrapper_sync.bare()
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["tests"][0]["result_id"] == "wrapper-result-pass"
    root = str(wrapper_sync.root.resolve())
    assert wrapper_sync.calls() == [("ting", root), ("jin", root)]
