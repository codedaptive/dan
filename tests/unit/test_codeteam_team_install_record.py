# codechi:test zut
"""codeteam_install_record.install_record: the installer's record read with defaults filled in, and ValueError on a bad file."""

import pytest

from dan.manifest.toml_text import toml_text
from dan.team.install import install_record


@pytest.mark.parametrize("content,expected,string_path", [
    pytest.param(None, {
        "exists": False, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="no-file"),
    pytest.param(
        '[harness]\nclaude_code = true\nother = false\n[branches]\n'
        'develop = "dev"\ncandidate = "stage"\nmain = "prod"\n[mirror]\nremote = "upstream"\n',
        {"exists": True, "harness": {"claude_code": True, "codex": False, "other": False}, "harness_bin": {},
         "branches": {"develop": "dev", "candidate": "stage", "main": "prod"},
         "mirror_remote": "upstream", "codex_hooks_sha256": None}, True, id="full-file-string-path"),
    pytest.param('[harness]\nother = true\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False, "other": True}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="missing-harness-key"),
    pytest.param('[branches]\ndevelop = "dev"\nmain = "prod"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "dev", "candidate": "candidate", "main": "prod"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="missing-branch-key"),
    pytest.param('[branches]\ndevelop = ""\ncandidate = "  "\nmain = "prod"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "prod"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="blank-branches"),
    pytest.param('[mirror]\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="missing-mirror-remote"),
    pytest.param('[mirror]\nremote = "  "\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="blank-mirror-remote"),
    pytest.param(
        '[harness]\nclaude_code = true\n[harness.codex]\n'
        'path = "/opt/homebrew/bin/codex"\nversion = "0.179.0"\n', {
            "exists": True, "harness": {"claude_code": True, "codex": True},
            "harness_bin": {"codex": {"path": "/opt/homebrew/bin/codex", "version": "0.179.0"}},
            "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
            "mirror_remote": "origin", "codex_hooks_sha256": None,
        }, False, id="codex-table"),
    pytest.param('[harness]\ncodex = true\n', {
        "exists": True, "harness": {"claude_code": False, "codex": True}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="codex-boolean"),
    pytest.param(toml_text({"harness": {"claude_code": True, "codex": {
        "path": "/opt/homebrew/bin/codex", "version": "0.179.0",
    }}}), {
        "exists": True, "harness": {"claude_code": True, "codex": True},
        "harness_bin": {"codex": {"path": "/opt/homebrew/bin/codex", "version": "0.179.0"}},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="codex-toml-round-trip"),
    pytest.param('[codex]\nhooks_sha256 = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin",
        "codex_hooks_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    }, False, id="codex-hooks-sha-literal"),
    pytest.param(toml_text({"codex": {"hooks_sha256":
        "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210"}}), {
        "exists": True, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin",
        "codex_hooks_sha256": "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210",
    }, False, id="codex-hooks-sha-toml-round-trip"),
    pytest.param('[codex]\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin", "codex_hooks_sha256": None,
    }, False, id="codex-hooks-sha-absent"),
    pytest.param('[codex]\nhooks_sha256 = 42\n', ValueError, False, id="codex-hooks-sha-integer"),
    pytest.param('[codex]\nhooks_sha256 = ""\n', ValueError, False, id="codex-hooks-sha-empty"),
    pytest.param('[codex]\nhooks_sha256 = "  "\n', ValueError, False, id="codex-hooks-sha-whitespace"),
    pytest.param('[codex]\nhooks_sha256 = "' + 'A' * 64 + '"\n', ValueError, False, id="codex-hooks-sha-uppercase"),
    pytest.param('[codex]\nhooks_sha256 = "' + 'a' * 63 + '"\n', ValueError, False, id="codex-hooks-sha-short"),
    pytest.param('[codex]\nhooks_sha256 = "' + 'a' * 65 + '"\n', ValueError, False, id="codex-hooks-sha-long"),
    pytest.param('[codex]\nhooks_sha256 = "' + 'a' * 63 + 'g"\n', ValueError, False, id="codex-hooks-sha-non-hex"),
    pytest.param('[harness.codex]\npath = "/bin/codex"\n', ValueError, False, id="codex-missing-version"),
    pytest.param('[harness.codex]\npath = "/bin/codex"\nversion = "1"\nextra = true\n',
                 ValueError, False, id="codex-extra-key"),
    pytest.param('[harness.codex]\npath = "  "\nversion = "1"\n', ValueError, False, id="codex-blank-path"),
    pytest.param('[harness.codex]\npath = "/bin/codex"\nversion = 1\n',
                 ValueError, False, id="codex-non-string-version"),
    pytest.param('[harness\n', ValueError, False, id="broken-toml"),
    pytest.param('[harness]\nclaude_code = "yes"\n', ValueError, False, id="wrong-harness-value"),
    pytest.param('harness = 5\n', ValueError, False, id="wrong-harness-table"),
    pytest.param('[branches]\ndevelop = 3\n', ValueError, False, id="wrong-branch-value"),
    pytest.param('[mirror]\nremote = 1\n', ValueError, False, id="wrong-remote-value"),
])
def test_install_record(tmp_path, content, expected, string_path, shared_files):
    path = tmp_path / "install.toml"
    if content is not None:
        shared_files.write(path, content)
    argument = str(path) if string_path else path
    if expected is ValueError:
        with pytest.raises(ValueError) as exc:
            install_record(argument, files=shared_files)
        assert str(path) in str(exc.value)
    else:
        assert install_record(argument, files=shared_files) == expected


def test_install_record_default_path(tmp_path, shared_files):
    path = tmp_path / ".codeteam" / "install.toml"
    shared_files.ensure_folder(path.parent)
    shared_files.write(path, '[harness]\nclaude_code = true\n[mirror]\nremote = "home-remote"\n')
    assert install_record(files=shared_files) == {
        "exists": True, "harness": {"claude_code": True, "codex": False}, "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "home-remote", "codex_hooks_sha256": None,
    }
