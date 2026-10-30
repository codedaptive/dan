"""rr.fingerprint.fingerprint: stable, order-independent, and sensitive to every input, the harness texts included."""
import re

import pytest

from rr.fingerprint import fingerprint, harness_texts
from rr.swiftshim import SWIFT_SHIM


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


# ---- the harness texts run.py fingerprints ------------------------------------------------------------------------

P_LINE, PROFILE, DISALLOWED = "Return your verdict.", "(version 1)\n", ["Agent", "WebFetch"]


def test_harness_texts_keys_and_shim():
    # Proves harness_texts carries exactly the four harness inputs, the swift shim text among them.
    h = harness_texts(P_LINE, PROFILE, DISALLOWED)
    assert set(h) == {"prompt_line", "sandbox_profile", "swift_shim", "disallowed_tools"}
    assert h["swift_shim"] == SWIFT_SHIM
    assert h["disallowed_tools"] == "Agent,WebFetch"


def test_fingerprint_changes_with_shim_text(files):
    # Proves one byte more in the shim text changes the fingerprint.
    agent, a, b = files
    base = fingerprint(agent, [a, b], "m", "high", harness_texts(P_LINE, PROFILE, DISALLOWED))
    other = fingerprint(agent, [a, b], "m", "high",
                        harness_texts(P_LINE, PROFILE, DISALLOWED, swift_shim=SWIFT_SHIM + " "))
    assert base != other


def test_harness_texts_matches_round1_dict(files):
    # Proves harness_texts fingerprints the same as round 1's literal harness dict (Designer-Model's run.py).
    agent, a, b = files
    literal = {"prompt_line": P_LINE, "sandbox_profile": PROFILE, "swift_shim": SWIFT_SHIM,
               "disallowed_tools": ",".join(DISALLOWED)}
    assert fingerprint(agent, [a, b], "m", "high", harness_texts(P_LINE, PROFILE, DISALLOWED)) == \
        fingerprint(agent, [a, b], "m", "high", literal)
