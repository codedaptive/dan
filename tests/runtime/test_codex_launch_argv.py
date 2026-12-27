# codechi:test zut
import hashlib

import pytest

from dan.manifest.check_codex_launch import check_codex_launch
from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.model.harness.harness import Harness
from dan.model.harness.selection import Selection
from dan.runtime.codex_launch_argv import codex_launch_argv


@pytest.mark.parametrize("thread_id,expected", [
    pytest.param(None, ["/opt/codex/bin/codex", "-C", "/w/team/lead", "-p", "{stem}",
                        "-m", "gpt-5.5", "-s", "danger-full-access", "-a", "never"], id="launch"),
    pytest.param("019a-thread", ["/opt/codex/bin/codex", "resume", "019a-thread", "-C", "/w/team/lead",
                                 "-p", "{stem}", "-m", "gpt-5.5", "-s", "danger-full-access",
                                 "-a", "never"], id="resume"),
])
def test_codex_launch_argv(thread_id, expected):
    profile = b'developer_instructions = "Be the lead."\n[plugins."ccdan@dan-acme"]\nenabled = true\n'
    stem = codex_profile_stem("acme", "lead", profile)
    argv = codex_launch_argv("/opt/codex/bin/codex", "/w/team/lead", stem,
                             Selection(Harness.CODEX, "gpt-5.5"), thread_id)
    assert argv == [stem if arg == "{stem}" else arg for arg in expected]
    hooks = b'{"hooks": {}}'
    assert check_codex_launch(
        "acme", "lead", profile,
        b'model_provider = "proxy"\n[model_providers.proxy]\nbase_url = "http://proxy.invalid/v1"\n',
        argv, policy=CodexPolicy("proxy", {"base_url": "http://proxy.invalid/v1"}), environ={},
        hooks_file=hooks, trusted_hooks_sha256=hashlib.sha256(hooks).hexdigest(), team_root="/w/team",
    ) is None
