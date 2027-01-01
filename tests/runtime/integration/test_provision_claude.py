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


@pytest.mark.parametrize("collisions,local,case", [
    (False, False, "normal"), (True, False, "normal"), (True, True, "normal"),
    (False, False, "untracked-directory"), (False, False, "untracked-link"),
    (False, False, "untracked-dangling-link"), (False, False, "tracked-link"),
    (True, False, "quiet-real"), (True, True, "local-link"), (True, True, "local-dangling-link"),
], ids=["free-names", "tracked-settings-and-rules", "tracked-settings-and-local",
        "untracked-directory", "untracked-link", "untracked-dangling-link", "tracked-link",
        "quiet-real", "local-link", "local-dangling-link"])
def test_provision_claude_tracked_directory(init_git_team, tmp_path, capsys, collisions, local, case):
    from dan.failures.parse_fault_line import parse_fault_line

    home, git, make = init_git_team
    session, team = make()
    tracked = team.repo / ".claude"
    tracked.mkdir()
    if case != "untracked-directory":
        (tracked / "PROJECT.md").write_text("project\n")
    old = tmp_path / "old-hooks"
    if case in ("untracked-link", "tracked-link"):
        old.mkdir()
    if case == "tracked-link":
        (tracked / "hooks").symlink_to(old)
    if collisions:
        (tracked / "settings.json").write_text('{"local": true}\n')
        (tracked / "rules").mkdir()
        (tracked / "rules/local.md").write_text("local rules\n")
    if local:
        if case in ("local-link", "local-dangling-link"):
            target = tmp_path / "other-settings.json"
            if case == "local-link":
                target.write_text('{"other": true}\n')
            (tracked / "settings.local.json").symlink_to(target)
        else:
            (tracked / "settings.local.json").write_text('{"repo": true}\n')
    if case != "untracked-directory":
        git("add", ".claude")
        git("commit", "-qm", "tracked claude")
    launch, memory = tmp_path / "launch", tmp_path / "memory"
    git("worktree", "add", "-qb", "launch", str(launch))
    for name in ("agents", "skills", "rules", "hooks", "commands"):
        (team.home / "claude" / name).mkdir(parents=True)
    (team.home / "claude/settings.json").write_text('{}\n')
    folder = launch / ".claude"
    if case == "untracked-directory":
        folder.mkdir()
        (folder / "settings.json").write_text('{"untracked": true}\n')
        assert session.provision_claude(team, launch, memory) is False
        assert sorted(p.name for p in folder.iterdir()) == ["settings.json"]
        assert (folder / "settings.json").read_text() == '{"untracked": true}\n'
        assert not memory.exists()
        assert f"{folder}: neither tracked by git nor codeteam's; team links not made" in capsys.readouterr().out
        return
    if case in ("untracked-link", "untracked-dangling-link"):
        (folder / "hooks").symlink_to(old)

    assert session.provision_claude(team, launch, memory, quiet=case != "normal") is True
    for name in ("agents", "skills", "hooks", "commands"):
        assert (folder / name).is_symlink()
        expected = old if name == "hooks" and case == "tracked-link" else team.home / "claude" / name
        assert (folder / name).resolve() == expected.resolve()
    if case in ("tracked-link", "local-link", "local-dangling-link"):
        name = "hooks" if case == "tracked-link" else "settings.local.json"
        assert f"{folder / name} is a link git tracks; left in place" in capsys.readouterr().out
    elif case == "quiet-real":
        assert f"{folder / 'rules'} is a real file or folder; left in place" in capsys.readouterr().out
    if collisions:
        assert not (folder / "settings.json").is_symlink()
        assert (folder / "settings.json").read_text() == '{"local": true}\n'
        assert not (folder / "rules").is_symlink()
        assert (folder / "rules/local.md").read_text() == "local rules\n"
        if local:
            if case in ("local-link", "local-dangling-link"):
                assert (folder / "settings.local.json").is_symlink()
                assert (folder / "settings.local.json").readlink() == target
            else:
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


def snapshot(path):
    if path.is_symlink():
        return ("link", str(path.readlink()))
    if path.is_dir():
        return {child.name: snapshot(child) for child in path.iterdir()}
    return path.read_bytes() if path.exists() else None


@pytest.mark.parametrize("case", [
    "missing-hooks", "missing-tracked-name", "untracked-link", "untracked-dangling-link", "foreign-directory",
])
def test_provision_claude_refresh_only_worktree(init_git_team, tmp_path, case):
    from dan.ports.session import WorktreePorts
    from dan.runtime.recover_zone_claude import recover_zone_claude

    _, git, make = init_git_team
    session, team = make()
    ports = WorktreePorts(files=session.ports.files, proc=session.ports.proc, git=session.ports.git)
    old = tmp_path / "old-hooks"
    old.mkdir()
    (old / "keep").write_text("keep\n")
    if case != "foreign-directory":
        (team.repo / ".claude").mkdir()
        (team.repo / ".claude/PROJECT.md").write_text("project\n")
        if case == "missing-tracked-name":
            (team.repo / ".claude/hooks").symlink_to(old)
        git("add", ".claude")
        git("commit", "-qm", "tracked claude")
    for name in ("agents", "skills", "rules", "hooks", "commands"):
        (team.home / "claude" / name).mkdir(parents=True)
    (team.home / "claude/settings.json").write_text("{}\n")
    app, neighbor = team.root / "zwt/app", team.root / "zwt/neighbor"
    for zone in (app, neighbor):
        git("worktree", "add", "-qb", zone.name, str(zone))
    folder = app / ".claude"
    if case == "foreign-directory":
        folder.mkdir()
        (folder / "settings.json").write_text('{"foreign": true}\n')
    else:
        for zone in (app, neighbor):
            session.provision_claude(team, zone, team.ledger(zone.name) / "memory", quiet=True)
            (zone / ".claude/hooks").unlink()
        if case == "untracked-link":
            (folder / "hooks").symlink_to(old)
        elif case == "untracked-dangling-link":
            (folder / "hooks").symlink_to(tmp_path / "gone")
    exclude = team.repo / ".git/info/exclude"
    excluded, neighbors, unrelated = snapshot(exclude), snapshot(neighbor / ".claude"), snapshot(old)
    status = [git("-C", str(zone), "status", "--porcelain") for zone in (app, neighbor)]
    expected = snapshot(folder)
    if case == "missing-hooks":
        expected["hooks"] = ("link", str(team.home / "claude/hooks"))

    def refresh():
        return recover_zone_claude(ports, app, team.home / "claude", team.ledger("app") / "memory")

    assert refresh() is (case == "missing-hooks")
    assert snapshot(folder) == expected
    assert refresh() is False
    assert snapshot(folder) == expected
    assert snapshot(exclude) == excluded
    assert snapshot(neighbor / ".claude") == neighbors
    assert snapshot(old) == unrelated
    assert not (tmp_path / "gone").exists()
    assert [git("-C", str(zone), "status", "--porcelain") for zone in (app, neighbor)] == status


@pytest.mark.parametrize("ignored,failure", [
    (set(), ""), ({"refocus"}, ""), ({"refocus", "zone-tests"}, ""),
    ({"refocus", "zone-tests"}, "symlink"), ({"refocus", "zone-tests"}, "check-ignore"),
], ids=["all-visible", "mixed", "all-ignored", "symlink-failure", "check-ignore-failure"])
def test_tracked_team_skills(runtime_session, shared_files, tmp_path, monkeypatch, ignored, failure):
    from dan.model.errors import ProcessError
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
    if failure:
        shared_files.ensure_folder(home / "zz-last")
    if failure == "symlink":
        symlink = shared_files.symlink

        def fail_second(path, target):
            if path == installed / "zone-tests":
                raise OSError("link failed")
            symlink(path, target)

        monkeypatch.setattr(shared_files, "symlink", fail_second)

    def git(call):
        assert call.argv[:3] == ("git", "-C", str(repo))
        if call.argv[3:] == ("rev-parse", "--path-format=absolute", "--git-common-dir"):
            return 0, Result(0, str(repo / ".git").encode())
        assert call.argv[3:5] == ("check-ignore", "-q")
        assert shared_files.is_link(repo / call.argv[5])
        assert "/" + call.argv[5] in shared_files.read_text(exclude).splitlines()
        if failure == "check-ignore" and call.argv[5] == ".claude/skills/zone-tests":
            raise ProcessError("git failed")
        return 0, Result(int(call.argv[5].split("/")[-1] not in ignored))

    ports = runtime_session.ports
    ports.proc.programs["git"] = git
    if failure:
        assert link_team_skills(ports, repo, home) == (["refocus"], ["zone-tests", "zz-last"])
        assert shared_files.link_target(installed / "refocus") == str(home / "refocus")
        return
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
