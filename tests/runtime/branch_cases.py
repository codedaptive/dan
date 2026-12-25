"""Branch records and FakeProc programs used across runtime tests."""
from pathlib import Path
from types import SimpleNamespace


def branch_team(manifest, repo):
    return SimpleNamespace(
        m=manifest, repo=repo, home=Path(repo) / "team", base="main", lab=False, exchange="exchange",
        integration="integration", prefix="lane/", product="codeteam",
        mirror_remote="/mirror", target="exchange",
    )


def git_program(respond):
    """Translate a branch scenario's git output to the byte streams consumed by FakeProc."""
    from dan.model.process import Result

    def program(request):
        reply = respond(list(request.argv), capture_output=True, text=True)
        stdout, stderr = reply.stdout, getattr(reply, "stderr", "")
        return 0, Result(reply.returncode,
                         stdout.encode() if isinstance(stdout, str) else stdout,
                         stderr.encode() if isinstance(stderr, str) else stderr)
    return program
