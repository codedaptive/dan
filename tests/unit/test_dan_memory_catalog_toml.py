# codechi:test zut
from pathlib import Path

import pytest

from dan.adapters.memory_catalog_toml import TomlMemoryCatalog
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.memory_access import memory_access


POLICY = '''
[memory-access.docs]
repo = "read-write"
central = "none"
handoff = "own"

[memory-access.security-reviewer]
repo = "read"
central = "none"
handoff = "own"
handoff_session_only = true
'''

CHANGED_POLICY = '''
[memory-access.docs]
repo = "read-write"
central = "read-write"
handoff = "own"

[memory-access.security-reviewer]
repo = "read"
central = "none"
handoff = "own"
handoff_session_only = true
'''

SESSION_POLICY = '''
[memory-access.docs]
repo = "read-write"
central = "none"
handoff = "own"

[memory-access.security-reviewer]
repo = "read"
central = "none"
handoff = "own"
handoff_session_only = true
'''


@pytest.mark.parametrize(
    "content,replacement,role,kind,scope,session,before,after",
    [
        pytest.param(POLICY, CHANGED_POLICY, "docs", "decision", "central", False,
                     "none", "write", id="policy-reloaded-after-rewrite"),
        pytest.param(POLICY, None, "docs", "decision", "repo", False,
                     "write", None, id="docs-repo"),
        pytest.param(POLICY, None, "security-reviewer", "decision", "repo", False,
                     "read", None, id="security-reviewer-repo"),
        pytest.param(POLICY, None, "request-lead", "decision", "repo", False,
                     "none", None, id="role-missing-from-file"),
        pytest.param(SESSION_POLICY, None, "security-reviewer", "handoff", "repo", False,
                     "none", None, id="session-only-outside-session"),
        pytest.param(SESSION_POLICY, None, "security-reviewer", "handoff", "repo", True,
                     "write", None, id="session-only-in-session"),
        pytest.param(None, None, "docs", "decision", "repo", False,
                     "none", None, id="missing-file"),
        pytest.param("[memory-access", None, "docs", "decision", "repo", False,
                     "none", None, id="invalid-file"),
        pytest.param('other = "value"', None, "docs", "decision", "repo", False,
                     "none", None, id="missing-table"),
        pytest.param("directory", None, "docs", "decision", "repo", False,
                     "none", None, id="unreadable-file"),
    ],
)
def test_toml_memory_catalog(content, replacement, role, kind, scope, session, before, after):
    files = FakeFiles(clock=FakeClock())
    path = Path("/policy.toml")
    if content == "directory":
        files.ensure_folder(path)
    elif content is not None:
        files.write_text(path, content)
    catalog = TomlMemoryCatalog(files, path)
    assert memory_access(catalog.memory_access(), role, kind, scope, session=session) == before
    if replacement is not None:
        files.write_text(path, replacement)
        assert memory_access(catalog.memory_access(), role, kind, scope, session=session) == after


@pytest.mark.parametrize(
    "content,role,kind,scope,session,expected",
    [
        pytest.param(POLICY, "docs", "decision", "repo", False, "write", id="product-policy-docs"),
        pytest.param(POLICY, "security-reviewer", "handoff", "repo", False, "none", id="product-policy-subagent"),
        pytest.param(POLICY, "security-reviewer", "handoff", "repo", True, "write", id="product-policy-session"),
        pytest.param(None, "docs", "decision", "repo", False, "none", id="missing-product-docs-repo"),
        pytest.param(None, "docs", "decision", "central", False, "none", id="missing-product-docs-central"),
        pytest.param(None, "docs", "handoff", "repo", True, "none", id="missing-product-docs-handoff"),
        pytest.param(None, "security-reviewer", "decision", "repo", False, "none", id="missing-product-security-repo"),
        pytest.param(None, "security-reviewer", "handoff", "repo", True, "none", id="missing-product-security-handoff"),
    ],
)
def test_toml_memory_catalog_for_product(content, role, kind, scope, session, expected):
    files = FakeFiles(clock=FakeClock())
    root = Path("/catalog")
    files.ensure_folder(root / "products" / "dan-2x")
    if content is not None:
        files.write_text(root / "products" / "dan-2x" / "memory-access.toml", content)
    catalog = TomlMemoryCatalog.for_product(files, root, "dan-2x")
    assert memory_access(catalog.memory_access(), role, kind, scope, session=session) == expected
