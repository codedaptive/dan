"""rr.fingerprint.fingerprint: stable, order-independent, and sensitive to every input, the harness texts included."""
import re

import pytest

from rr.fingerprint import fingerprint


@pytest.fixture
def files(tmp_path):
    agent = tmp_path / "change-reviewer.md"
    agent.write_bytes(b"agent body\n")
    a = tmp_path / "rule-a.md"
    a.write_bytes(b"rule a\n")
    b = tmp_path / "skill-b.md"
    b.write_bytes(b"skill b\n")
    return agent, a, b


def test_same_inputs_same_hex(files):
    agent, a, b = files
    f1 = fingerprint(agent, [a, b], "gpt-6.1-sol", "xhigh")
    f2 = fingerprint(agent, [a, b], "gpt-6.1-sol", "xhigh")
    assert f1 == f2
    assert re.fullmatch(r"[0-9a-f]{64}", f1)


def test_extra_files_order_irrelevant(files):
    agent, a, b = files
    assert fingerprint(agent, [a, b], "m", "high") == fingerprint(agent, [b, a], "m", "high")


def test_agent_byte_changes(files):
    agent, a, b = files
    base = fingerprint(agent, [a, b], "m", "high")
    agent.write_bytes(b"agent bodx\n")
    assert fingerprint(agent, [a, b], "m", "high") != base


def test_extra_file_byte_changes(files):
    agent, a, b = files
    base = fingerprint(agent, [a, b], "m", "high")
    b.write_bytes(b"skill c\n")
    assert fingerprint(agent, [a, b], "m", "high") != base


def test_model_changes(files):
    agent, a, b = files
    assert fingerprint(agent, [a, b], "m1", "high") != fingerprint(agent, [a, b], "m2", "high")


def test_effort_changes(files):
    agent, a, b = files
    assert fingerprint(agent, [a, b], "m", "high") != fingerprint(agent, [a, b], "m", "xhigh")


def test_harness_text_changes(files):
    agent, a, b = files
    h = {"prompt_line": "Return your verdict.", "sandbox_profile": "(version 1)"}
    base = fingerprint(agent, [a, b], "m", "high", h)
    assert base != fingerprint(agent, [a, b], "m", "high")
    assert base != fingerprint(agent, [a, b], "m", "high", {**h, "prompt_line": "Return your verdict!"})
    assert base != fingerprint(agent, [a, b], "m", "high", {**h, "sandbox_profile": "(version 1)\n"})
    assert base == fingerprint(agent, [a, b], "m", "high", dict(reversed(list(h.items()))))
