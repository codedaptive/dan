# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.trust import Trust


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
