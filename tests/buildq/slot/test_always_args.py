# codechi:test zut
import pytest

from dan.buildq.slot.always_args import always_args
from dan.buildq.slot.always_refused import AlwaysRefused


@pytest.mark.parametrize("args,expected", [
    pytest.param(["--", "cctao-x", "check"], (None, None, ["cctao-x", "check"]), id="bare-command"),
    pytest.param(["--", "/usr/bin/true"], (None, None, ["/usr/bin/true"]), id="absolute-command"),
    pytest.param(["--deadline", "30", "--", "tool", "a"], (30.0, None, ["tool", "a"]), id="deadline"),
    pytest.param(["--deadline", "1.5", "--", "tool", "--", "b"], (1.5, None, ["tool", "--", "b"]), id="first-separator"),
    pytest.param(["--record", "out.json", "--", "tool"], (None, "out.json", ["tool"]), id="record"),
    pytest.param(["--deadline", "2", "--record", "out.json", "--", "tool"],
                 (2.0, "out.json", ["tool"]), id="deadline-before-record"),
    pytest.param(["--record", "out.json", "--deadline", "2", "--", "tool"],
                 (2.0, "out.json", ["tool"]), id="record-before-deadline"),
    pytest.param(["--record", "--", "tool"], None, id="missing-record-value"),
    pytest.param(["--record", "a", "--record", "b", "--", "tool"], None, id="duplicate-record"),
    pytest.param(["tool"], None, id="missing-separator"),
    pytest.param(["--"], None, id="missing-command"),
    pytest.param(["--deadline"], None, id="missing-deadline-value"),
    pytest.param(["--deadline", "no", "--", "tool"], None, id="nonnumeric-deadline"),
    pytest.param(["--deadline", "0", "--", "tool"], None, id="zero-deadline"),
    pytest.param(["--deadline", "-1", "--", "tool"], None, id="negative-deadline"),
    pytest.param(["--unknown", "--", "tool"], None, id="unknown-option"),
    pytest.param(["--", "bin/x"], None, id="relative-path"),
    pytest.param(["--", "./x"], None, id="dot-relative-path"),
    *[pytest.param(["--", name], None, id=f"gated-{name}")
      for name in ("ccjin", "xcodebuild", "swift", "cargo", "cctao")],
    pytest.param(["--", "/usr/bin/swift"], None, id="absolute-gated"),
])
def test_always_args(args, expected):
    if expected is not None:
        assert always_args(args) == expected
        return
    with pytest.raises(AlwaysRefused) as refused:
        always_args(args)
    assert refused.value.code == 2
    assert len(str(refused.value).splitlines()) == 1
    assert str(refused.value).startswith("ccdan slot:")
