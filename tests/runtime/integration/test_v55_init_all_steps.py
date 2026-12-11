import json
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["hand-step-missing", "all-present", "trust-false", "bundle", "land-fails"])
def test_v55_init_all_steps(runtime_codeteam, v55_zone_team, capfd, case, tmp_path, monkeypatch):
    fixture = v55_zone_team
    team = fixture.team
    args = SimpleNamespace(all_lanes=False, lanes="runtime", dry_run=False, manifest=str(team.manifest))
    halted = team.home / "HALTED"
    if case == "hand-step-missing":
        mission = team.manifest.parent / "MISSION.md"
        mission.unlink()
        with pytest.raises(SystemExit) as error:
            runtime_codeteam.cmd_init(team, args)
        assert str(error.value) == (
            f"init stops at a hand step:\n  step 1, mission: write {mission} from the mission template "
            f"(docs/mission-template.md), or set mission = \"<path>\" in {team.manifest}")
        assert not halted.exists()
        return

    if case == "land-fails":
        land = tmp_path / "land-fails"
        land.write_text('#!/bin/sh\nif [ "$2" = install-hook ]; then\n'
                        '  echo "install-hook failed" >&2\n  exit 1\nfi\nexit 0\n')
        land.chmod(0o755)
        monkeypatch.setenv("CODETEAM_LAND", str(land))
        with pytest.raises(SystemExit, match="install-hook failed"):
            runtime_codeteam.cmd_init(team, args)
        assert halted.exists()
        return

    claude_json = team.manifest.parent / "claude.json"
    before = claude_json.read_bytes()
    if case == "trust-false":
        team.manifest.write_text("trust = false\n" + team.manifest.read_text())
        team = runtime_codeteam.Team(team.manifest)
    if case == "bundle":
        team.manifest.write_text("\n".join(
            line for line in team.manifest.read_text().splitlines() if not line.startswith("claude_source = ")
        ) + "\n")
        team = runtime_codeteam.Team(team.manifest)
        (fixture.home / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py").unlink()
        tools = tmp_path / "tools"
        tools.mkdir()
        root = Path(__file__).resolve().parents[3]
        for name in ("bin", "share", "v2", "roles"):
            (tools / name).symlink_to(root / name, target_is_directory=True)
        monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", tools)
        bundle = tools / "agents-bundle"
        for name, content in {
            "agents/alpha.md": "alpha agent\n",
            "skills/first/SKILL.md": "first skill\n",
            "rules/product.md": "{{team}} {{repo}} {{base_branch}} {{checkout}} {{zones}}\n",
            "rules/team-layout.md": "{{team}} {{repo}} {{base_branch}} {{checkout}} {{zones}}\n",
            "hooks/settings.json": '{"hooks": [], "guard_hooks": []}',
            "hooks/effort-ladders.json": '{"ladder": ["low", "high"]}',
            "models.json": '{"models": ["sample"]}',
            "manifest.json": '{"catalog_commit": "0123456789abcdef0123456789abcdef01234567"}',
        }.items():
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
    runtime_codeteam.cmd_init(team, args)
    output = capfd.readouterr().out.splitlines()
    if case == "trust-false":
        assert claude_json.read_bytes() == before
        assert any(str(team.manifest) in line and "trust" in line.lower() and "skip" in line.lower()
                   for line in output)
        return
    projects = json.loads(claude_json.read_text())["projects"]
    assert projects
    assert all(entry["hasTrustDialogAccepted"] and entry["hasCompletedProjectOnboarding"]
               for entry in projects.values())
    assert halted.exists()
    if case == "bundle":
        assert (team.home / "claude" / "catalog.json").is_file()
        assert not fixture.generator_log.exists()
    else:
        assert [team.manifest.stem, "--install", str(team.root)] in [
            json.loads(line) for line in fixture.generator_log.read_text().splitlines()]
    if fixture.codegraph_log.exists():
        assert not any(line.startswith("project pin") for line in fixture.codegraph_log.read_text().splitlines())
    verbs = ("ensure-ccwuji", "install-hook", "alpha-install", "service install")
    assert fixture.land_log.exists(), "init did not run the land entries"
    assert fixture.land_log.read_text().splitlines() == [f"{team.manifest} {verb}" for verb in verbs]
    assert not any("still to run:" in line and any(verb in line for verb in verbs) for line in output)
    assert any(line.startswith(f"== {team.manifest.stem}") for line in output)
    assert all("(factory)" not in line and "codeteam launch" not in line for line in output)
    assert output[-2] == f"Next: after one throwaway work order passes (docs/new-team.md step 11), remove {halted}"
    assert output[-1] == f"done. Next: {runtime_codeteam.TOOL_DIR}/v2/bin/codeteam2 up {team.manifest}"
