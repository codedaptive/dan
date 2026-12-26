"""Branch records and FakeProc programs used across runtime tests."""
from types import SimpleNamespace


def branch_team(manifest, repo):
    return SimpleNamespace(
        m=manifest, repo=repo, base="main", lab=False, exchange="exchange",
        integration="integration", prefix="lane/", product="codeteam",
        origin_cleanup=False, target="exchange",
    )


def list_origin_heads(programs, *branches):
    """Make the installed git program list these branches on origin, each at commit a."""
    from dan.model.process import Result

    answer = programs["git"]
    listed = "".join(f"a\trefs/heads/{b}\n" for b in branches).encode()

    def program(request):
        reply = answer(request)
        return (0, Result(0, listed)) if request.argv[3] == "ls-remote" else reply

    programs["git"] = program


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
