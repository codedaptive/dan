# codechi:test zit
import pytest

from dan.adapters.files import LocalFiles
from dan.runtime.codex_hooks_record import codex_hooks_record
from dan.team.install import install_record


HOOKS_SHA256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.mark.parametrize("existing,expected", [
    pytest.param(None, {
        "exists": True,
        "harness": {"claude_code": False, "codex": False},
        "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin",
        "codex_hooks_sha256": HOOKS_SHA256,
    }, id="no-record"),
    pytest.param(
        '[harness]\nclaude_code = true\ncodex = {path = "/opt/codex/bin/codex", version = "0.179.0"}\n'
        '[branches]\ndevelop = "develop-1.x"\n[mirror]\nremote = "backup"\n',
        {
            "exists": True,
            "harness": {"claude_code": True, "codex": True},
            "harness_bin": {"codex": {"path": "/opt/codex/bin/codex", "version": "0.179.0"}},
            "branches": {"develop": "develop-1.x", "candidate": "candidate", "main": "main"},
            "mirror_remote": "backup",
            "codex_hooks_sha256": HOOKS_SHA256,
        }, id="kept"),
    pytest.param(
        '[codex]\nhooks_sha256 = "0000000000000000000000000000000000000000000000000000000000000000"\n',
        {
            "exists": True,
            "harness": {"claude_code": False, "codex": False},
            "harness_bin": {},
            "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
            "mirror_remote": "origin",
            "codex_hooks_sha256": HOOKS_SHA256,
        }, id="replaced"),
])
def test_codex_hooks_record(tmp_path, existing, expected):
    path = tmp_path / "home" / ".codeteam" / "install.toml"
    if existing is not None:
        path.parent.mkdir(parents=True)
        path.write_text(existing)

    assert codex_hooks_record(LocalFiles(), b"abc", path) == HOOKS_SHA256
    assert install_record(path, files=LocalFiles()) == expected
