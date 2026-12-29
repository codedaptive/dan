# codechi:test zit
"""codeteam_install_record.install_record: the installer's record read with defaults filled in, and ValueError on a bad file."""

import pytest

from dan.team.install import install_record


@pytest.mark.parametrize("content,expected,string_path,team", [
    pytest.param(None, {
        "exists": False, "harness": {"claude_code": False, "codex": False},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "hooks_sha256": None,
    }, False, None, id="no-file"),
    pytest.param(
        '[harness]\nclaude_code = true\nother = false\n[branches]\n'
        'develop = "dev"\ncandidate = "stage"\nmain = "prod"\n',
        {"exists": True, "harness": {"claude_code": True, "codex": False, "other": False},
         "branches": {"develop": "dev", "candidate": "stage", "main": "prod"}, "hooks_sha256": None},
        True, None, id="full-file-string-path"),
    pytest.param('[harness]\nother = true\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False, "other": True},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "hooks_sha256": None,
    }, False, None, id="missing-harness-key"),
    pytest.param('[branches]\ndevelop = "dev"\nmain = "prod"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False},
        "branches": {"develop": "dev", "candidate": "candidate", "main": "prod"},
        "hooks_sha256": None,
    }, False, None, id="missing-branch-key"),
    pytest.param('[branches]\ndevelop = ""\ncandidate = "  "\nmain = "prod"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "prod"},
        "hooks_sha256": None,
    }, False, None, id="blank-branches"),
    pytest.param('[harness]\ncodex = true\n[codex.hooks_sha256]\nalpha = "abc123"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": True},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "hooks_sha256": "abc123",
    }, False, "alpha", id="codex-team-hooks"),
    pytest.param('[codex.hooks_sha256]\nalpha = "abc123"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": False},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "hooks_sha256": None,
    }, False, "beta", id="missing-team-hooks"),
    pytest.param('[harness]\ncodex = true\n[codex]\npath = "/opt/tools/codex"\nversion = "1.2.3"\n'
                 '[codex.hooks_sha256]\nalpha = "abc123"\n', {
        "exists": True, "harness": {"claude_code": False, "codex": True},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "hooks_sha256": "abc123", "codex_path": "/opt/tools/codex", "codex_version": "1.2.3",
    }, False, "alpha", id="codex-install-metadata"),
    pytest.param('[codex]\npath = "bin/codex"\n', ValueError, False, None, id="relative-codex-path"),
    pytest.param('[harness]\nclaude_code = true\n[harness.codex]\npath = "/old/codex"\nversion = "1.2"\n', {
        "exists": True, "harness": {"claude_code": True, "codex": False},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "hooks_sha256": None,
    }, False, None, id="legacy-codex-table-ignored"),
    pytest.param('[harness\n', ValueError, False, None, id="broken-toml"),
    pytest.param('[harness]\nclaude_code = "yes"\n', ValueError, False, None, id="wrong-harness-value"),
    pytest.param('harness = 5\n', ValueError, False, None, id="wrong-harness-table"),
    pytest.param('[branches]\ndevelop = 3\n', ValueError, False, None, id="wrong-branch-value"),
])
def test_install_record(tmp_path, content, expected, string_path, team, shared_files):
    path = tmp_path / "install.toml"
    if content is not None:
        shared_files.write(path, content)
    argument = str(path) if string_path else path
    if expected is ValueError:
        with pytest.raises(ValueError) as exc:
            install_record(argument, files=shared_files, team=team)
        assert str(path) in str(exc.value)
    else:
        assert install_record(argument, files=shared_files, team=team) == {
            "codex_path": None, "codex_version": None, **expected}


def test_install_record_default_path(tmp_path, shared_files):
    path = tmp_path / ".codeteam" / "install.toml"
    shared_files.ensure_folder(path.parent)
    shared_files.write(path, '[harness]\nclaude_code = true\n')
    assert install_record(files=shared_files) == {
        "exists": True, "harness": {"claude_code": True, "codex": False},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "hooks_sha256": None, "codex_path": None, "codex_version": None,
    }
