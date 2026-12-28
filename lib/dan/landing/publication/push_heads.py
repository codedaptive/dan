from dan.landing.shared.commands import die, git
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.model.text_without_credentials import text_without_credentials
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam
from dan.runtime.git import git_error_line
from dan.runtime.mirror_target import mirror_target


def push_heads(ports: LandingPorts, team: LandingTeam, base: str, commit: str, *, verify_origin: bool = False) -> None:
    name, _ = checkpoint_remote_reason({"heads_remote": getattr(team, "heads_remote", None),
                                        "local_only": getattr(team, "local_only", False)})
    if name is None or (name == "origin" and not verify_origin):
        return
    remote = name if name == "origin" else mirror_target(ports, team)
    shown = text_without_credentials(name)
    prefix = f"publish: {shown} {text_without_credentials(base)} failed: "
    if not remote:
        message = (f"{prefix}{shown} is not a configured git remote; published {commit}; "
                   "the landing record is kept")
        die(ports, " ".join(message.splitlines()), 1)
    ref = f"refs/heads/{base}"
    env = {**ports.env, "GIT_TERMINAL_PROMPT": "0"}

    def read_tip():
        result = git(ports, team.repo, "ls-remote", remote, ref, check=False, env=env)
        if result.returncode:
            return "", result
        return next(iter(result.stdout.split()), ""), result

    found, _ = read_tip()
    if found == commit:
        return
    if name == "origin":
        reason = ("ccwuji's publish did not reach origin; the landing record is kept: "
                  "land-verdict pass checks again")
    else:
        push = git(ports, team.repo, "push", remote, f"{commit}:{ref}", check=False, env=env)
        found, read = read_tip()
        if found == commit:
            return
        reason = "the landing record is kept: land-verdict pass pushes again" + _git_reason(push, read)
    message = f"{prefix}published {commit}, read back {text_without_credentials(found) or 'none'}; {reason}"
    die(ports, " ".join(message.splitlines()), 1)


def _git_reason(push, read) -> str:
    failed = push if push.returncode else read
    if not failed.returncode:
        return ""
    return f": {text_without_credentials(git_error_line(failed))[:160]}"
