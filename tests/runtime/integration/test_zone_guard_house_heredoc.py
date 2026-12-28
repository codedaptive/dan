# codechi:test rit
import shlex

import pytest

from zone_guard_harness_fixtures import built, guard_decision, harness  # noqa: F401


CASES = [
    pytest.param('git commit -m "$(cat <<\'EOF\'\nFix it, don\'t "break"\nrm {X}\nEOF\n)"', "allow", id="git-m"),
    pytest.param('git commit --message "$(cat <<\'EOF\'\nFix it, don\'t "break"\nrm {X}\nEOF\n)"', "allow", id="git-message"),
    pytest.param('ccwuji save "$(cat <<\'EOF\'\nFix it, don\'t "break"\nrm {X}\nEOF\n)"', "allow", id="ccwuji-save"),
    pytest.param('codeteam say M general X NOTE Y "$(cat <<\'EOF\'\nFix it, don\'t "break"\nrm {X}\nEOF\n)"', "allow", id="codeteam-say"),
    pytest.param('codeteam2 say M general X NOTE Y "$(cat <<\'EOF\'\nFix it, don\'t "break"\nrm {X}\nEOF\n)"', "allow", id="codeteam2-say"),
    pytest.param('ccdan say M general X NOTE Y "$(cat <<\'EOF\'\nFix it, don\'t "break"\nrm {X}\nEOF\n)"', "allow", id="ccdan-say"),
    pytest.param('bash -c "$(cat <<\'EOF\'\nrm {X}\nEOF\n)"', "target", id="bash-c"),
    pytest.param('eval "$(cat <<\'EOF\'\nrm {X}\nEOF\n)"', "target", id="eval"),
    pytest.param('frob "$(cat <<\'EOF\'\nrm {X}\nEOF\n)"', "target", id="unknown-command"),
    pytest.param("git commit -m $(cat <<'EOF'\nrm {X}\nEOF\n)", "target", id="unquoted-substitution"),
    pytest.param('git commit -m "x $(cat <<\'EOF\'\nrm {X}\nEOF\n)"', "target", id="partial-argument"),
    pytest.param('ccwuji save a "$(cat <<\'EOF\'\nrm {X}\nEOF\n)"', "target", id="extra-sentence-operand"),
    pytest.param('git commit -m "$(cat <<EOF\nrm {X}\nEOF\n)"', "target", id="unquoted-delimiter"),
    pytest.param('frob "$(cat <<\'EOF\'\nit\'s done\nEOF\n)"', "could not read", id="unknown-unreadable"),
]


@pytest.mark.parametrize("command,expected", CASES)
def test_zone_guard_house_heredoc(guard, command, expected):
    result = guard.decide("Bash", {"command": command.replace("{X}", shlex.quote(str(guard.b / "f")))}, str(guard.a))
    if expected == "allow":
        assert result is None
    else:
        assert result is not None
        if expected == "could not read":
            assert "could not read" in result
        else:
            assert str(guard.b / "f") in result


@pytest.mark.parametrize("command,expected", CASES)
def test_harness_guard_house_heredoc(run_hook, harness, command, expected):
    target = shlex.quote(str(harness[0]["R"] / "x"))
    assert guard_decision(run_hook, harness, command.replace("{X}", target)) == (
        "allow" if expected == "allow" else "deny"
    )
