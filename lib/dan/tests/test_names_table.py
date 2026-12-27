# codechi:test zut
import re

import pytest

from dan.paths.check_prefixes import CHECK_PREFIXES
from dan.paths.checkout_path import checkout_path
from dan.paths.command_name import command_name
from dan.paths.env_name import env_name
from dan.paths.env_prefix import env_prefix
from dan.paths.new_stored_names import NEW_STORED
from dan.paths.old_stored_names import OLD_STORED
from dan.paths.program_name import program_name
from dan.paths.stored_names import StoredNames
from dan.paths.team import TEAM


@pytest.mark.parametrize("tool,expected", [
    pytest.param("codeteam", "ccdan", id="codeteam"),
    pytest.param("codeteam-land", "ccdan land", id="land"),
    pytest.param("codeteam2", "ccdan loop", id="loop"),
    pytest.param("codeteam-slot", "ccdan slot", id="slot"),
    pytest.param("codeteam-buildq", "ccdan buildq", id="buildq"),
    pytest.param("codeteam-watchdog", "ccdan watchdog", id="watchdog"),
    pytest.param("ccdan", "ccdan", id="passthrough-ccdan"),
    pytest.param("git", "git", id="passthrough-git"),
    pytest.param("zone-tool", "zone-tool", id="passthrough-zone-tool"),
    pytest.param("watch-agent", "watch-agent", id="passthrough-watch-agent"),
    pytest.param("ccjin", "ccjin", id="passthrough-ccjin"),
    pytest.param("cargo", "cargo", id="passthrough-cargo"),
    pytest.param("dan", "dan", id="passthrough-dan"),
    pytest.param("codeteamx", "codeteamx", id="passthrough-codeteamx"),
    pytest.param("", None, id="reject-empty"),
])
def test_program_name(tool: str, expected: str | None) -> None:
    if expected is None:
        with pytest.raises(ValueError, match=r"\A" + re.escape("empty program name") + r"\Z"):
            program_name(tool)
    else:
        assert program_name(tool) == expected


@pytest.mark.parametrize("args,expected", [
    pytest.param((), "ccdan", id="default"),
    pytest.param(("codeteam2",), "ccdan", id="loop"),
    pytest.param(("codeteam-land",), "ccdan", id="land"),
    pytest.param(("codeteam-question",), "ccdan", id="question"),
    pytest.param(("ccwuji",), "ccwuji", id="ccwuji"),
    pytest.param(("git",), "git", id="git"),
    pytest.param(("",), None, id="reject-empty"),
])
def test_command_name(args: tuple[str, ...], expected: str | None) -> None:
    if expected is None:
        with pytest.raises(ValueError, match=r"\A" + re.escape("empty program name") + r"\Z"):
            command_name(*args)
    else:
        assert command_name(*args) == expected


@pytest.mark.parametrize("expected", [pytest.param("CCDAN_", id="ccdan")])
def test_env_prefix(expected: str) -> None:
    assert env_prefix() == expected


@pytest.mark.parametrize("key,expected", [
    pytest.param("CODETEAM_INSTALL_ROOT", "CODETEAM_INSTALL_ROOT", id="install-root"),
    pytest.param("CODETEAM_MANIFEST", "CODETEAM_MANIFEST", id="manifest"),
    pytest.param("CODETEAM_QUEUE_CONF", "CODETEAM_QUEUE_CONF", id="queue-conf"),
    pytest.param("CODETEAM_", "CODETEAM_", id="prefix"),
    pytest.param("CCDAN_MANIFEST", "CCDAN_MANIFEST", id="passthrough-ccdan"),
    pytest.param("HOME", "HOME", id="passthrough-home"),
    pytest.param("codeteam_manifest", "codeteam_manifest", id="passthrough-lowercase"),
    pytest.param("", None, id="reject-empty"),
])
def test_env_name(key: str, expected: str | None) -> None:
    if expected is None:
        with pytest.raises(ValueError, match=r"\A" + re.escape("empty environment key") + r"\Z"):
            env_name(key)
    else:
        assert env_name(key) == expected


@pytest.mark.parametrize("actual,expected", [
    pytest.param(TEAM, "ccdan", id="team"),
])
def test_team(actual: str, expected: str) -> None:
    assert actual == expected


@pytest.mark.parametrize("actual,expected", [
    pytest.param(CHECK_PREFIXES, ("dan-proof-", "dan-tool-check-", "dan-base-reds-", "dan-zit-"), id="check-prefixes"),
])
def test_check_prefixes(actual: tuple[str, ...], expected: tuple[str, ...]) -> None:
    assert actual == expected


@pytest.mark.parametrize("team,expected", [
    pytest.param("ccdan", "~/devlop/team-ccdan/design/ccdan", id="ccdan"),
    pytest.param("moot", "~/devlop/team-moot/design/moot", id="moot"),
])
def test_checkout_path(team: str, expected: str) -> None:
    assert checkout_path(team) == expected


@pytest.mark.parametrize("instance,field,expected", [
    pytest.param(NEW_STORED, "made_by", "ccdan land", id="new-made-by"),
    pytest.param(NEW_STORED, "author", "ccdan", id="new-author"),
    pytest.param(NEW_STORED, "sender", "ccdan", id="new-sender"),
    pytest.param(NEW_STORED, "session", "codeteam", id="new-session"),
    pytest.param(OLD_STORED, "made_by", "codeteam-land", id="old-made-by"),
    pytest.param(OLD_STORED, "author", "codeteam", id="old-author"),
    pytest.param(OLD_STORED, "sender", "codeteam", id="old-sender"),
    pytest.param(OLD_STORED, "session", "codeteam", id="old-session"),
    pytest.param(OLD_STORED, "test_guards", "codeteam-test-guards.json", id="old-test-guards"),
    pytest.param(OLD_STORED, "check_output", "codeteam-check-output.txt", id="old-check-output"),
    pytest.param(OLD_STORED, "warm_zone_lock", "codeteam-warm-zone.lock", id="old-warm-zone-lock"),
    pytest.param(OLD_STORED, "warm_lock", "codeteam-warm.lock", id="old-warm-lock"),
    pytest.param(OLD_STORED, "widen", "codeteam-widen.json", id="old-widen"),
    pytest.param(NEW_STORED, "test_guards", "ccdan-test-guards.json", id="new-test-guards"),
    pytest.param(NEW_STORED, "check_output", "ccdan-check-output.txt", id="new-check-output"),
    pytest.param(NEW_STORED, "warm_zone_lock", "ccdan-warm-zone.lock", id="new-warm-zone-lock"),
    pytest.param(NEW_STORED, "warm_lock", "codeteam-warm.lock", id="new-warm-lock"),
    pytest.param(NEW_STORED, "widen", "ccdan-widen.json", id="new-widen"),
    pytest.param(OLD_STORED, "provenance", "codeteam-provenance.jsonl", id="old-provenance"),
    pytest.param(OLD_STORED, "effort_cache", "codeteam", id="old-effort-cache"),
    pytest.param(OLD_STORED, "zone_guard_actor", "codeteam-zone-guard", id="old-zone-guard-actor"),
    pytest.param(NEW_STORED, "provenance", "ccdan-provenance.jsonl", id="new-provenance"),
    pytest.param(NEW_STORED, "effort_cache", "ccdan", id="new-effort-cache"),
    pytest.param(NEW_STORED, "zone_guard_actor", "ccdan-zone-guard", id="new-zone-guard-actor"),
    pytest.param(OLD_STORED, "email", "codeteam-land@localhost", id="old-email"),
    pytest.param(OLD_STORED, "adopt", "codeteam-adopt", id="old-adopt"),
    pytest.param(OLD_STORED, "hook_config_prefix", "hook.codeteam-land.", id="old-hook-config-prefix"),
    pytest.param(OLD_STORED, "check_ref_prefix", "refs/codeteam/check/", id="old-check-ref-prefix"),
    pytest.param(NEW_STORED, "email", "ccdan@local", id="new-email"),
    pytest.param(NEW_STORED, "adopt", "ccdan-adopt", id="new-adopt"),
    pytest.param(NEW_STORED, "hook_config_prefix", "hook.ccdan-land.", id="new-hook-config-prefix"),
    pytest.param(NEW_STORED, "check_ref_prefix", "refs/ccdan/check/", id="new-check-ref-prefix"),
])
def test_stored_names(instance: StoredNames, field: str, expected: str) -> None:
    assert isinstance(instance, StoredNames)
    assert getattr(instance, field) == expected
