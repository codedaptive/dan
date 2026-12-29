# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.init.provision import trust_step
from dan.runtime.trust import Trust


@pytest.mark.parametrize("case", ["missing", "bad-json", "non-object", "existing-object"])
def test_trust_folders(case):
    tmp_path = Path("/home/owner")
    clock = FakeClock()
    files = FakeFiles(tmp_path, clock=clock, home=tmp_path)
    cfg = tmp_path / ".claude.json"
    paths = [str(tmp_path / "one"), str(tmp_path / "two")]
    original = {
        "other": {"keep": True},
        "projects": {paths[0]: {"custom": "keep"}, "elsewhere": {"custom": 42}},
    }
    contents = {"bad-json": b'{"projects":', "non-object": b'[1]\n',
                "existing-object": json.dumps(original).encode()}
    if case != "missing":
        files.write(cfg, contents[case])
    lines, warnings = [], []
    module = Trust(SimpleNamespace(files=files, env={}, clock=clock))
    module.say_line, module.warn = lines.append, warnings.append
    result = module.trust_folders(paths)

    assert isinstance(result, tuple) and len(result) == 2
    if case in ("bad-json", "non-object"):
        assert files.read_bytes(cfg) == contents[case]
        assert len(warnings) == 1 and str(cfg) in warnings[0]
        assert not lines
    else:
        expected = {"projects": {path: {"hasTrustDialogAccepted": True,
                                        "hasCompletedProjectOnboarding": True} for path in paths}}
        if case == "existing-object":
            expected["other"] = {"keep": True}
            expected["projects"][paths[0]]["custom"] = "keep"
            expected["projects"]["elsewhere"] = {"custom": 42}
        assert json.loads(files.read_text(cfg)) == expected
        assert result[0] == len(paths)
        if case == "missing":
            assert len(lines) == 1 and str(cfg) in lines[0]
            assert not warnings


@pytest.mark.parametrize("entry_point", ["trust_step", "cmd_trust"])
@pytest.mark.parametrize("case, initial, expected", [
    ("inside-rules", {},
     {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}),
    ("outside-rules", {"hasClaudeMdExternalIncludesApproved": True},
     {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True,
      "hasClaudeMdExternalIncludesApproved": True}),
], ids=["inside-rules", "outside-rules"])
def test_trust_step_director_includes(runtime_session, shared_files, tmp_path, entry_point, case, initial, expected):
    root = tmp_path / "team"
    home = root / "director"
    cfg = tmp_path / ".claude.json"
    path = str(home)
    runtime_session.ports.env["CODETEAM_CLAUDE_JSON"] = str(cfg)
    shared_files.ensure_folder(home)
    outside = tmp_path / "outside" / "notes.md"
    imported = root / "team" / "claude" / "rules" / "global.md" if case == "inside-rules" else outside
    shared_files.write_text(home / "CLAUDE.md", f"@{imported}\n")
    shared_files.write_text(cfg, json.dumps({"projects": {path: initial}}))
    t = SimpleNamespace(m={}, root=root, repo=tmp_path / "repo", assistants={"Director-Q": {"agent": "director"}},
                        staff=lambda: ["Director-Q"], assistant_cwd=lambda name: home,
                        team_file=tmp_path / "team.json", product="test")
    shared_files.write_text(t.team_file, json.dumps({"lanes": {}}))

    if entry_point == "trust_step":
        trust_step(runtime_session, t, {"lanes": {}})
    else:
        Trust.cmd_trust(runtime_session, t, None)

    projects = json.loads(shared_files.read_text(cfg))["projects"]
    assert projects[path] == expected
    assert projects[str(root)] == {
        "hasTrustDialogAccepted": True,
        "hasCompletedProjectOnboarding": True,
    }
