# codechi:test zit
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("present", [False, True])
def test_provision_claude(runtime_session, shared_files, tmp_path, present):
    t = SimpleNamespace(repo=tmp_path / "repo", home=tmp_path / "home", m={})
    launch, memory = tmp_path / "zwt/app", tmp_path / "ledger/memory"
    shared_files.ensure_folder(t.home / "claude/agents")
    if present:
        shared_files.ensure_folder(launch)
    runtime_session.ports.mkdir = lambda path, **kw: shared_files.ensure_folder(path)
    assert runtime_session.provision_claude(t, launch, memory) is present
    assert shared_files.exists(launch) is present
    if present:
        folder = launch / ".claude"
        assert shared_files.read_text(folder / ".gitignore") == "*\n"
        assert shared_files.resolve(folder / "agents") == t.home / "claude/agents"
        assert shared_files.resolve(folder / "agent-memory") == memory


@pytest.mark.parametrize("collisions,local", [(False, False), (True, False), (True, True)],
                         ids=["free-names", "tracked-settings-and-rules", "tracked-settings-and-local"])
def test_provision_claude_tracked_directory(init_git_team, tmp_path, collisions, local):
    from dan.failures.parse_fault_line import parse_fault_line

    home, git, make = init_git_team
    session, team = make()
    tracked = team.repo / ".claude"
    tracked.mkdir()
    (tracked / "PROJECT.md").write_text("project\n")
    if collisions:
        (tracked / "settings.json").write_text('{"local": true}\n')
        (tracked / "rules").mkdir()
        (tracked / "rules/local.md").write_text("local rules\n")
    if local:
        (tracked / "settings.local.json").write_text('{"repo": true}\n')
    git("add", ".claude")
    git("commit", "-qm", "tracked claude")
    launch, memory = tmp_path / "launch", tmp_path / "memory"
    git("worktree", "add", "-qb", "launch", str(launch))
    for name in ("agents", "skills", "rules", "hooks", "commands"):
        (team.home / "claude" / name).mkdir(parents=True)
    (team.home / "claude/settings.json").write_text('{}\n')

    assert session.provision_claude(team, launch, memory) is True
    folder = launch / ".claude"
    for name in ("agents", "skills", "hooks", "commands"):
        assert (folder / name).is_symlink()
        assert (folder / name).resolve() == (team.home / "claude" / name).resolve()
    if collisions:
        assert not (folder / "settings.json").is_symlink()
        assert (folder / "settings.json").read_text() == '{"local": true}\n'
        assert not (folder / "rules").is_symlink()
        assert (folder / "rules/local.md").read_text() == "local rules\n"
        if local:
            assert not (folder / "settings.local.json").is_symlink()
            assert (folder / "settings.local.json").read_text() == '{"repo": true}\n'
        else:
            assert (folder / "settings.local.json").is_symlink()
            assert (folder / "settings.local.json").resolve() == (team.home / "claude/settings.json").resolve()
    else:
        for name in ("settings.json", "rules"):
            assert (folder / name).is_symlink()
            assert (folder / name).resolve() == (team.home / "claude" / name).resolve()
        assert not (folder / "settings.local.json").exists()
        assert not (folder / "settings.local.json").is_symlink()
    assert (folder / "agent-memory").is_symlink()
    assert (folder / "agent-memory").resolve() == memory.resolve()
    assert not (folder / ".gitignore").exists()
    assert git("-C", str(launch), "status", "--porcelain") == ""
    if local:
        log = home / ".local/state/code-chi/tool-faults.log"
        assert log.is_file()
        lines = log.read_text().splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert launch.name in fault.reason
        assert str(folder / "settings.json") in fault.folder
        assert str(folder / "settings.local.json") in fault.folder
    assert session.provision_claude(team, launch, memory, quiet=local) is False
    if local:
        assert log.read_text().splitlines() == lines
        assert git("-C", str(launch), "status", "--porcelain") == ""


@pytest.mark.parametrize("ignored", [set(), {"refocus"}, {"refocus", "zone-tests"}],
                         ids=["all-visible", "mixed", "all-ignored"])
def test_tracked_team_skills(runtime_session, shared_files, tmp_path, ignored):
    from dan.model.process import Result
    from dan.runtime.provision import link_team_skills

    repo, home = tmp_path / "repo", tmp_path / "skills"
    installed = repo / ".claude/skills"
    exclude = repo / ".git/info/exclude"
    shared_files.ensure_folder(exclude.parent)
    shared_files.write_text(exclude, "# fixture\n")
    shared_files.ensure_folder(installed / "up1")
    shared_files.write_text(installed / "up1/SKILL.md", "upstream\n")
    for name in ("up1", "refocus", "zone-tests", ".private"):
        shared_files.ensure_folder(home / name)
    shared_files.write_text(home / "not-a-skill", "not a directory")

    def git(call):
        assert call.argv[:3] == ("git", "-C", str(repo))
        if call.argv[3:] == ("rev-parse", "--path-format=absolute", "--git-common-dir"):
            return 0, Result(0, str(repo / ".git").encode())
        assert call.argv[3:5] == ("check-ignore", "-q")
        assert shared_files.is_link(repo / call.argv[5])
        assert "/" + call.argv[5] in shared_files.read_text(exclude).splitlines()
        return 0, Result(int(call.argv[5].split("/")[-1] not in ignored))

    ports = runtime_session.ports
    ports.proc.programs["git"] = git
    candidates = ["refocus", "zone-tests"]
    linked, refused = sorted(ignored), sorted(set(candidates) - ignored)
    assert link_team_skills(ports, repo, home) == (linked, refused)
    assert link_team_skills(ports, repo, home) == ([], refused)
    assert shared_files.list_folder(installed) == sorted(["up1", *linked])
    for name in linked:
        assert shared_files.link_target(installed / name) == str(home / name)
    assert shared_files.read_text(installed / "up1/SKILL.md") == "upstream\n"
    assert shared_files.read_text(exclude).splitlines() == [
        "# fixture", "# team skills linked into a tracked .claude/skills",
        "/.claude/skills/refocus", "/.claude/skills/up1", "/.claude/skills/zone-tests",
    ]
