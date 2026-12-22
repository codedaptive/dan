from collections.abc import Callable

from dan.landing.checks.proof import failures, prove_at
from dan.landing.findings.fix_forward import fix_forward
from dan.landing.owners.paths import fix_forward_owner
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def base_reds(
    ports: LandingPorts, team: LandingTeam, failed: set[str], *, key: str, commit: str,
    request_tree: str | None = None, prove: Callable[[str], set[str] | None] | None = None,
) -> set[str]:
    try:
        if request_tree is not None:
            base = commit
            answer = prove_at(ports, team, base, level="zut", base=ports.git_history.resolve(request_tree))
            proven = None if answer["exit"] == 3 else failures(answer)
        else:
            bases = ports.git_history.merge_bases(str(team.repo), commit, team.m.get("base", "main"), first=True)
            if not bases:
                return failed
            base = bases[0]
            if prove is not None:
                proven = prove(base)
            else:
                answer = prove_at(ports, team, base, level="zit", base=None)
                proven = None if answer["exit"] == 3 else failures(answer)
    except GitError as error:
        ports.emit(f"Cannot prove the base for {key}: {error}", file=ports.stderr())
        return failed
    if proven is None:
        return failed
    inherited = failed & proven
    for test in sorted(inherited):
        fix_forward(
            ports, team, by="base-red", key=key, commit=base,
            owner=fix_forward_owner(ports, team, test.partition("::")[0]),
            where=test, what=f"{test} already failed on the base {base}",
            why=f"{key} | {test} also failed on the base {base}, so it does not hold this change",
        )
    return failed - inherited
