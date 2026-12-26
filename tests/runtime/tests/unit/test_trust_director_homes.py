# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.trust import Trust


@pytest.mark.parametrize("trust, approved, initial, expected", [
    (True, True, {}, {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True,
                      "hasClaudeMdExternalIncludesApproved": True}),
    (True, False, {"hasClaudeMdExternalIncludesApproved": True},
     {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}),
    (False, False, {"hasClaudeMdExternalIncludesApproved": True, "custom": 1}, {"custom": 1}),
], ids=["approved", "withheld-was-approved", "trust-off-withheld-was-approved"])
def test_trust_director_homes(trust, approved, initial, expected):
    home = Path("/home/owner")
    root, director = home / "team", home / "director"
    clock = FakeClock()
    files = FakeFiles(home, clock=clock, home=home)
    files.ensure_folder(director)
    rules = root / "team" / "claude" / "rules"
    files.ensure_folder(rules)
    imported = rules / "global.md" if approved else home / "outside.md"
    files.write_text(imported, "content")
    files.write_text(director / "CLAUDE.md", f"@{imported}\n")
    cfg = home / ".claude.json"
    elsewhere = {"hasClaudeMdExternalIncludesApproved": True, "custom": 42}
    files.write_text(cfg, json.dumps({"projects": {str(director): initial, "elsewhere": elsewhere}}))
    team = SimpleNamespace(m={"trust": trust}, root=root, assistants={"Director-Q": {"agent": "director"}},
                           assistant_cwd=lambda name: director)
    lines = []
    module = Trust(SimpleNamespace(files=files, env={}, clock=clock))
    module.say_line = lines.append
    module.trust_director_homes(team)

    assert json.loads(files.read_text(cfg))["projects"] == {str(director): expected, "elsewhere": elsewhere}
    if approved:
        assert lines == []
    else:
        assert len(lines) == 1
        assert "Director-Q" in lines[0]
        assert str(imported) in lines[0]
