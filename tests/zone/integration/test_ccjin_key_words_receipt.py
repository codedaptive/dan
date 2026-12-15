"""Input changes must not reuse a command receipt, and identical inputs may."""
import pytest
from dan.fakes.ccjin import Check
from dan.zone.ccjin_command_run import ccjin_command_run


@pytest.mark.parametrize("name,values,words", [
    ("MOOT_X", ("1", "2"), ("MOOT_X=1", "MOOT_X=2")),
    ("PYTEST_ARGS", ("-k test_one", ""), ("PYTEST_ARGS=-k test_one", "")),
    ("CODETEAM_RIT_SELECTOR", ("rit_", "other"), ("CODETEAM_RIT_SELECTOR=rit_", "CODETEAM_RIT_SELECTOR=other")),
    ("CODETEAM_KINDS_BY_NAME", ("0", "1"), ("", "CODETEAM_KINDS_BY_NAME=1")),
])
def test_command_receipt_identity(zone_ports, name, values, words):
    p = zone_ports
    p.env["ZONE_TEST_KEY_VARS"] = "MOOT_X CODETEAM_RIT_SELECTOR CODETEAM_KINDS_BY_NAME"
    p.jin.files = {"pkg/source": b"ok"}
    for word in words:
        command = ("env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1",
                   *([word] if word else []), "run-tests")
        p.jin.commands[command] = Check(("pkg",), lambda inputs: inputs["pkg/source"] == b"ok")

    def run(root, argv):
        return p.jin.answer(root, argv, env=p.env)[0]

    for value, count in zip((*values, values[-1]), (1, 2, 2)):
        p.env[name] = value
        assert ccjin_command_run(p.cwd, ["run-tests"], run, ports=p) == 0
        assert len(p.jin.results) == count
