# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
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


@pytest.mark.parametrize("initial, includes, withheld, expected", [
    ({}, True, False, {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True,
                       "hasClaudeMdExternalIncludesApproved": True}),
    ({"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}, True, False,
     {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True,
      "hasClaudeMdExternalIncludesApproved": True}),
    ({"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True,
      "hasClaudeMdExternalIncludesApproved": True}, False, True,
     {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}),
], ids=["include-new", "include-trusted-not-approved", "withheld-was-approved"])
def test_trust_folders_director_includes(initial, includes, withheld, expected):
    home = Path("/home/owner")
    clock = FakeClock()
    files = FakeFiles(home, clock=clock, home=home)
    cfg = home / ".claude.json"
    path = str(home / "director")
    projects = {"elsewhere": {"hasClaudeMdExternalIncludesApproved": True, "custom": 42}}
    if initial:
        projects[path] = initial
    files.write_text(cfg, json.dumps({"projects": projects}))
    trust = Trust(SimpleNamespace(files=files, env={}, clock=clock))
    trust.trust_folders([path], includes=[path] if includes else [], withheld=[path] if withheld else [])

    assert json.loads(files.read_text(cfg))["projects"] == {
        path: expected, "elsewhere": {"hasClaudeMdExternalIncludesApproved": True, "custom": 42}}
