# codechi:test zut
"""Contract for seat and agent access to handoffs."""
import pytest


@pytest.mark.parametrize("seat,action,target,agent,allowed,tokens", [
    pytest.param("orc", "read", None, None, True, (), id="team-self"),
    pytest.param("orc", "read", "lead", None, True, (), id="team-other"),
    pytest.param("narrow", "read", "lead", None, False, ("[memory-access.repo-designer]",), id="narrowed-other"),
    pytest.param("orc", "read-write", "lead", None, False, (), id="team-other-write"),
    pytest.param("lead", "read", None, None, True, (), id="own-self"),
    pytest.param("lead", "read", "peer", None, False, (), id="own-other"),
    pytest.param("runner", "read", None, None, False, (), id="none-self"),
    pytest.param("runner", "read", "lead", None, False, (), id="none-other"),
    pytest.param("runner", "read", "ghost", None, False, ("[memory-access.test-runner]",), id="refused-before-unknown-target"),
    pytest.param("orc", "read", "ghost", None, False, ("ghost", "/scratch/team.toml"), id="unknown-target"),
    pytest.param("orc", "read", None, "test-writer", False, (), id="agent-narrower"),
    pytest.param("lead", "read", "peer", "repo-designer", False, (), id="agent-wider"),
    pytest.param("lead", "read", None, "repo-designer", True, (), id="agent-wider-self"),
    pytest.param("orc", "read", None, "request-lead", True, (), id="agent-narrower-self"),
    pytest.param("lead", "read", None, "request-lead-2", True, (), id="numbered-agent-self"),
    pytest.param("lead", "read", None, "ghost-agent", False, ("ghost-agent", "/scratch/team.toml", "[memory-access.ghost-agent]"), id="unknown-agent"),
])
def test_memory_check(memory_check, seat, action, target, agent, allowed, tokens):
    result = memory_check(seat)("repo", "handoff", action, target=target, agent=agent)
    if allowed:
        assert result is None
    else:
        assert isinstance(result, str) and result
        for token in tokens:
            assert token in result
