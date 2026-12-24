# codechi:test zit
import json
from io import StringIO

import pytest

from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.session import CheckPorts
from dan.runtime.check_team.setup import check


@pytest.mark.parametrize("case", [
    "extra-skill", "bare-skill", "stale-catalog", "extra-agent", "catalog-agent", "all-present",
    "broken-skills-link", "memory-with-plugin", "memory-with-plugin-installed", "memory-without-plugin",
    "memory-without-entry", "seat-folder-missing",
])
def test_check_team_seat_skills(tmp_path, shared_files, case):
    files = shared_files
    manifest = tmp_path / "example.toml"
    files.write_text(manifest, f'product = "example"\nrepo = {json.dumps(str(tmp_path))}\n'
                     f'worktree_root = {json.dumps(str(tmp_path))}\n')
    bundle = tmp_path / "team" / "claude"
    files.ensure_folder(bundle)
    files.write_text(bundle / "catalog.json", json.dumps({
        "files": {"skills": ["code-index", "zone-tests"], "agents": ["lead.md"]},
        "catalog_commit": "abc",
    }))
    if case in ("memory-with-plugin", "memory-with-plugin-installed", "memory-without-entry"):
        plugin = "another@market-two" if case == "memory-without-entry" else "mootx01@market-one"
        record = tmp_path / ".claude" / "plugins" / "installed_plugins.json"
        files.ensure_folder(record.parent)
        files.write_text(record, json.dumps({"plugins": {plugin: []}}))
    cwd = tmp_path / "seat"
    skills = cwd / ".claude" / "skills"
    agents = cwd / ".claude" / "agents"
    if case == "broken-skills-link":
        files.ensure_folder(skills.parent)
        files.symlink(skills, tmp_path / "absent")
    elif case != "seat-folder-missing":
        names = ["code-index", "zone-tests"]
        if case == "stale-catalog":
            names.remove("code-index")
        if case in ("extra-skill", "memory-with-plugin-installed"):
            names.append("codegraph" if case == "extra-skill" else "memory")
        for name in names:
            files.ensure_folder(skills / name)
            files.write_text(skills / name / "SKILL.md", "installed")
        if case == "bare-skill":
            files.ensure_folder(skills / "codegraph")
        files.ensure_folder(agents)
        for name in (["lead.md", "extra.md"] if case == "extra-agent" else ["lead.md"]):
            files.write_text(agents / name, "installed")
    proc = FakeProc(files.clock, files=files)
    proc.programs.update({name: lambda request: (0, Result(0)) for name in ("git", "make")})
    out = StringIO()
    ports = CheckPorts(files=files, proc=proc, stdout=lambda: out, home=tmp_path,
                       root=tmp_path, catalog=tmp_path / "catalog", uid=0, env={},
                       package_checks=lambda repo, lanes: [], record_ignore_checks=lambda f: [],
                       failure=lambda: None, find_tool=lambda *a: None)
    check(ports, str(manifest), seats=lambda path: [("alpha", cwd)])
    lines = out.getvalue().splitlines()
    fixes = [line for line in lines if line.startswith("  FIX ") and "alpha" in line]
    if case == "broken-skills-link":
        assert len(fixes) == 1 and "broken link" in fixes[0]
    elif case == "seat-folder-missing":
        assert not fixes
        assert any(line.startswith("  INFO ") and "alpha" in line for line in lines)
    elif case == "extra-skill":
        assert len(fixes) == 1 and "skill codegraph installed, not in catalog.json" in fixes[0]
        assert str(skills / "codegraph") in fixes[0] and "names skill" not in fixes[0]
    elif case == "stale-catalog":
        assert len(fixes) == 1 and "catalog.json names skill code-index, not installed" in fixes[0]
        assert str(skills / "code-index") in fixes[0] and "not in catalog.json" not in fixes[0]
    elif case == "extra-agent":
        assert len(fixes) == 1 and "agent extra.md installed, not in catalog.json" in fixes[0]
        assert str(agents / "extra.md") in fixes[0]
    elif case == "memory-with-plugin":
        assert len(fixes) == 1 and "skill memory missing" in fixes[0]
    else:
        assert not fixes
        assert "  PASS seat alpha: all shipped skills installed" in lines
