# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.trust import Trust


@pytest.mark.parametrize("case", ["missing", "bad-json", "non-object", "existing-object", "includes",
                                  "trusted-not-approved", "withheld"])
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
    if case in ("trusted-not-approved", "withheld"):
        entry = {"hasTrustDialogAccepted": True}
        if case == "withheld":
            entry.update(hasClaudeMdExternalIncludesApproved=True, hasCompletedProjectOnboarding=True)
        contents[case] = json.dumps({"projects": {paths[0]: entry}}).encode()
    if case not in ("missing", "includes"):
        files.write(cfg, contents[case])
    lines, warnings = [], []
    module = Trust(SimpleNamespace(files=files, env={}, clock=clock))
    module.say_line, module.warn = lines.append, warnings.append
    if case in ("includes", "trusted-not-approved"):
        result = module.trust_folders(paths, includes=[paths[0]])
    elif case == "withheld":
        result = module.trust_folders(paths, withheld=[paths[0]])
    else:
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
        if case in ("includes", "trusted-not-approved"):
            expected["projects"][paths[0]]["hasClaudeMdExternalIncludesApproved"] = True
            assert "hasClaudeMdExternalIncludesApproved" not in json.loads(files.read_text(cfg))["projects"][paths[1]]
        assert json.loads(files.read_text(cfg)) == expected
        assert result[0] == len(paths)
        if case == "missing":
            assert len(lines) == 1 and str(cfg) in lines[0]
            assert not warnings
