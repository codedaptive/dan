"""Shared setup for sandbox user-config containment regressions; no real user config is written."""

from contextlib import contextmanager
import inspect
import sys

import pytest


_JJ_CONFIG_WRITE = """from pathlib import Path
import sys
home, event, sandbox, unrelated = map(Path, (str(Path.home()), *sys.argv[1:]))
root = home / '.config' / 'jj'
if str(event) == 'sandbox_user_config':
    (root / 'config.toml').write_text('[user]\\nname = "unexpected sandbox write"\\n')
else:
    repo = sandbox if str(event) == 'sandbox_repo_registration' else unrelated
    payload = str(repo / 'repo' / '.jj' / 'repo').encode()
    size, encoded = len(payload), bytearray()
    while size > 127:
        encoded.append((size & 127) | 128)
        size >>= 7
    encoded.append(size)
    entry = root / 'repos' / 'written-during-command'
    entry.mkdir(parents=True)
    (entry / 'metadata.binpb').write_bytes(b'\\x0a' + encoded + payload)
"""


@pytest.fixture
def jj_user_config_case(tmp_path, monkeypatch):
    home = tmp_path / "isolated-home"
    (home / ".config" / "jj").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    # Import after HOME is contained. These are the existing exported fixture
    # functions, not fakes of TeamSandbox or its command runner.
    from test_land_v55_real import TeamSandbox, config_state, repository_seed, sandbox

    seed = inspect.unwrap(repository_seed)()

    @contextmanager
    def legacy_sandbox():
        # This is the existing zone consumer's one-argument export contract:
        # its TeamSandbox lives in pytest tmp_path, not the module's SEED.
        root = tmp_path / "legacy-sandbox"
        root.mkdir()
        before = config_state(home / ".config" / "jj")
        try:
            yield TeamSandbox(root, seed)
        finally:
            assert config_state(home / ".config" / "jj") == before, "legacy user config changed (R-27)"

    def exercise(event):
        if event == "legacy_sandbox_repo_registration":
            fixture = legacy_sandbox()
            event = "sandbox_repo_registration"
        else:
            fixture = contextmanager(inspect.unwrap(sandbox))(seed)
        with fixture as box:
            assert box.env["HOME"] == str(home)
            box.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    _JJ_CONFIG_WRITE,
                    event,
                    str(box.root),
                    str(tmp_path / "unrelated-team"),
                ]
            )

    return exercise
