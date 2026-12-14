"""Judge the checkout a push names, including git -C and shell cd prefixes."""
import os
import re

from dan.model.errors import GitError, ProcessError


def target(ctx, c):
    m = re.search(r"git\s+-C\s+(\"[^\"]+\"|\x27[^\x27]+\x27|\S+)[^;&|]*\bpush\b", c)
    if not m:
        m = re.search(r"(?:^|&&|;)\s*cd\s+(\"[^\"]+\"|\x27[^\x27]+\x27|\S+)\s*(?:&&|;)[^;|]*\bgit\b[^;&|]*\bpush\b", c)
    return ctx.expand(m.group(1).strip("\"'")) if m else "."


def gate(ctx, ts, mode):
    def audit(result, details):
        ctx.ports.files.append(ctx.LOG, f"{ts} | gate-push | mode={mode} | result={result} | {details}\n")

    folder = target(ctx, ctx.stdin.read())
    git = ctx.ports.git
    try:
        directory = ctx.ports.files.realpath(os.path.join(ctx.cwd, folder))
        if not ctx.isdir(directory):
            raise GitError("not a folder")
        repo = git.root(directory)
    except GitError:
        audit("passthrough", f"reason=target_unknown | dir={folder}")
        return
    try:
        git.resolve(repo)
        branch = ctx.branch(repo)
    except GitError:
        branch = "HEAD"
    reasons = []
    try:
        if git.status(repo, untracked="no"):
            reasons.append("uncommitted_files")
    except GitError:
        pass
    try:
        email = git.log(repo, limit=1)[0].email
    except (GitError, IndexError):
        email = ""
    if not re.search(r"(skippy|bilby|smythe|adams|nagatha|simms|kong)@", email):
        reasons.append(f"unrecognized_commit_author={email}")
    if repo.endswith(("/fulcrum", "/inclined")) and branch == "main":
        try:
            lines = ctx.ports.proc.run(["ps", "aux"]).text().splitlines()
        except ProcessError:
            lines = ()
        if any("grep" not in line and re.search("micro[-_]wormhole", line, re.I) for line in lines):
            reasons.append("wormhole_running_main_push_to_product_repo")
    details = f"repo={repo} | branch={branch}"
    if not reasons:
        audit("allow", details)
        return
    violations = "".join(f"{reason}; " for reason in reasons)
    audit("block" if mode == "block" else "warn", f"{details} | violations={violations}")
    if mode == "block":
        ctx.output('{"permissionDecision": "deny", "reason": "git push to '
                   f'{repo} (branch {branch}) blocked. Violations: {violations}'
                   'If push is intentional and the violations are expected, set CLAUDE_HOOK_MODE=warn '
                   'for this session OR fix the violations and retry."}')
