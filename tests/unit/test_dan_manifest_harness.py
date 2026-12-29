# codechi:test zut
import tomllib

import pytest

from dan.manifest.harness_of import harness_of
from dan.manifest.install_record_write import install_record_write
from dan.manifest.install_record import install_record


@pytest.mark.parametrize("manifest,seat,expected", [
    pytest.param({}, "orc", "claude", id="default-orc"),
    pytest.param({"harness": "codex"}, "orc", "codex", id="team-orc"),
    pytest.param({"harness": "agy"}, "orc", "agy", id="team-agy"),
    pytest.param({"harness": "grok"}, "orc", "grok", id="team-grok"),
    pytest.param({"harness": "claude", "assistants": [{"name": "reviewer", "harness": "agy"}]},
                 "reviewer", "agy", id="assistant-agy"),
    pytest.param({"harness": "codex", "lanes": [{"name": "shared", "harness": "grok"}]},
                 "shared", "grok", id="lane-grok"),
    pytest.param({"harness": "codex", "assistants": [{"name": "reviewer"}]},
                 "reviewer", "codex", id="assistant-inherits-team"),
    pytest.param({"harness": "codex", "lanes": [{"name": "shared"}]},
                 "shared", "codex", id="lane-inherits-team"),
    pytest.param({"harness": "claude", "assistants": [{"name": "reviewer", "harness": "codex"}]},
                 "reviewer", "codex", id="assistant-overrides-team"),
    pytest.param({"harness": "codex", "lanes": [{"name": "shared", "harness": "claude"}]},
                 "shared", "claude", id="lane-overrides-team"),
    pytest.param({"assistants": [{"name": "reviewer", "harness": "other"}]},
                 "reviewer", ValueError, id="unknown-assistant-harness"),
    pytest.param({"harness": "other", "lanes": [{"name": "shared"}]},
                 "shared", ValueError, id="unknown-team-harness"),
])
def test_harness_of(manifest, seat, expected):
    if expected is ValueError:
        with pytest.raises(ValueError, match=seat):
            harness_of(manifest, seat)
    else:
        assert harness_of(manifest, seat) == expected


@pytest.mark.parametrize("codex_args", [
    pytest.param({}, id="without-codex-metadata"),
    pytest.param({"codex_path": "/opt/tools/codex", "codex_version": "1.2.3"}, id="with-codex-metadata"),
    pytest.param({"codex_path": "bin/codex"}, id="relative-codex-path"),
])
@pytest.mark.parametrize("content,default_path,expected", [
    pytest.param(None, False, {
        "harness": {"codex": True},
        "codex": {"hooks_sha256": {"alpha": "a" * 64}},
    }, id="new-team"),
    pytest.param(
        '[harness]\nclaude_code = true\ncodex = false\n'
        '[branches]\ndevelop = "dev"\ncandidate = "stage"\nmain = "prod"\n'
        '[mirror]\nremote = "backup"\n[codex.hooks_sha256]\nbeta = "other"\n',
        False,
        {"harness": {"claude_code": True, "codex": True},
         "branches": {"develop": "dev", "candidate": "stage", "main": "prod"},
         "mirror": {"remote": "backup"},
         "codex": {"hooks_sha256": {"alpha": "a" * 64, "beta": "other"}}},
        id="add-team-preserving-existing"),
    pytest.param(
        '[harness]\nclaude_code = true\ncodex = false\n'
        '[branches]\ndevelop = "dev"\ncandidate = "stage"\nmain = "prod"\n'
        '[mirror]\nremote = "backup"\n[codex.hooks_sha256]\nalpha = "old"\nbeta = "other"\n',
        False,
        {"harness": {"claude_code": True, "codex": True},
         "branches": {"develop": "dev", "candidate": "stage", "main": "prod"},
         "mirror": {"remote": "backup"},
         "codex": {"hooks_sha256": {"alpha": "a" * 64, "beta": "other"}}},
        id="replace-and-preserve"),
    pytest.param(
        '[harness]\nclaude_code = true\n[codex]\npath = "/opt/old/codex"\nversion = "0.9"\n'
        '[branches]\ndevelop = "dev"\ncandidate = "stage"\nmain = "prod"\n'
        '[codex.hooks_sha256]\nbeta = "other"\n', False,
        {"harness": {"claude_code": True, "codex": True},
         "branches": {"develop": "dev", "candidate": "stage", "main": "prod"},
         "codex": {"path": "/opt/old/codex", "version": "0.9",
                   "hooks_sha256": {"alpha": "a" * 64, "beta": "other"}}}, id="preserve-codex-metadata"),
    pytest.param(None, True, {
        "harness": {"codex": True},
        "codex": {"hooks_sha256": {"alpha": "a" * 64}},
    }, id="default-path"),
])
def test_install_record_write(tmp_path, shared_files, content, default_path, expected, codex_args):
    path = tmp_path / ".codeteam" / "install.toml" if default_path else tmp_path / "install.toml"
    shared_files.ensure_folder(path.parent)
    if content is not None:
        shared_files.write(path, content)
    if codex_args.get("codex_path") == "bin/codex":
        with pytest.raises(ValueError) as caught:
            install_record_write(None if default_path else path, files=shared_files,
                                 team="alpha", hooks_sha256="a" * 64, **codex_args)
        assert str(path) in str(caught.value)
        return
    assert install_record_write(None if default_path else path, files=shared_files,
                                team="alpha", hooks_sha256="a" * 64, **codex_args) is None
    if codex_args:
        expected = {**expected, "codex": {**expected["codex"], "path": "/opt/tools/codex", "version": "1.2.3"}}
    assert tomllib.loads(shared_files.read_text(path)) == expected
    record = install_record(path, files=shared_files, team="alpha")
    assert record["harness"]["codex"] is True
    assert record["hooks_sha256"] == "a" * 64
    assert record["codex_path"] == expected["codex"].get("path")
    assert record["codex_version"] == expected["codex"].get("version")
    if content is not None:
        assert record["harness"]["claude_code"] is True
        assert record["branches"] == {"develop": "dev", "candidate": "stage", "main": "prod"}
        assert install_record(path, files=shared_files, team="beta")["hooks_sha256"] == "other"
