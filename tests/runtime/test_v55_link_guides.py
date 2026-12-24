# codechi:test zit
from types import SimpleNamespace

from dan.model.process import Result
from dan.runtime.guides import cmd_link_guides


def test_link_guides_uses_coordinator_name(runtime_session, shared_files, team):
    team.repo_name, team.target = "repo", "exchange"
    wt = team.root / "repo-exchange-cli"
    shared_files.ensure_folder(wt)
    shared_files.write_text(wt / "AGENTS.md", "guide\n")
    runtime_session.save_json(team.team_file, {"lanes": {"cli": {"guide": "AGENTS.md"}}})
    calls = []

    def git(request):
        calls.append(request)
        return 0, Result(0)

    runtime_session.ports.proc.programs["git"] = git
    cmd_link_guides(runtime_session, team, SimpleNamespace())

    assert shared_files.is_link(wt / "CLAUDE.md")
    assert shared_files.link_target(wt / "CLAUDE.md") == "AGENTS.md"
    assert [list(call.argv) for call in calls] == [
        ["git", "-C", str(wt), "status", "--porcelain", "--untracked-files=no"],
        ["git", "-C", str(wt), "add", "CLAUDE.md"],
        ["git", "-C", str(wt), "commit", "-q", "-m", "docs(cli): CLAUDE.md links to the lane guide"],
    ]
    for call in calls[1:]:
        assert call.env["GIT_AUTHOR_NAME"] == "Coordinator-cli"
        assert call.env["GIT_COMMITTER_NAME"] == "Coordinator-cli"
