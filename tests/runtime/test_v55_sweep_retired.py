# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

from branch_cases import branch_team as team
from branch_cases import git_program


def test_sweep_keeps_retired_work_order_branch(runtime_session, tmp_path, capsys):
    t = team({"land": {"enabled": True}}, tmp_path)
    t.root, t.backup = tmp_path, True
    wo_dir = Path(t.root) / "land" / "wo"
    runtime_session.ports.files.ensure_folder(wo_dir)
    runtime_session.ports.files.write_text(wo_dir / "x.retired.json", '{}')
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        args = argv[3:]
        output = ""
        if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
            output = "base main\na wo/cli/x\n"
        elif args == ["ls-remote", "--heads", "origin"]:
            output = "a refs/heads/wo/cli/x\n"
        elif args[:2] == ["for-each-ref", "--merged=main"]:
            output = "wo/cli/x\n"
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    runtime_session.ports.proc.programs["git"] = git_program(run)
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, dry_run=False)
    assert ["git", "-C", str(tmp_path), "branch", "-D", "wo/cli/x"] not in calls
    assert not any(call[3:4] == ["push"] for call in calls)
    assert "wo/cli/x" not in capsys.readouterr().out
