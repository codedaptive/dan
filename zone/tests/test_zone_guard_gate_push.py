# codechi:test zit
"""Push decisions, target selection and exact audit records."""
import pytest

from dan.hooks.gate_push import gate
from dan.hooks.session import Session
from dan.model.process import Result
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("command,author,dirty,running,mode,outcome,violations", [
    ("git push", "bilby@example.org", False, False, "block", "allow", ""),
    ("cd ../fulcrum && git push", "other@example.org", False, False, "warn", "warn",
     "unrecognized_commit_author=other@example.org; "),
    ('git -C "~/fulcrum" push', "other@example.org", True, True, "block", "block",
     "uncommitted_files; unrecognized_commit_author=other@example.org; wormhole_running_main_push_to_product_repo; "),
    ("git -C nowhere push", "", False, False, "block", "passthrough", ""),
])
def test_push(command, author, dirty, running, mode, outcome, violations):
    repo = "/home/fulcrum"
    ctx = Session(**hook_inputs(raw=command, cwd=repo))
    git = ctx.ports.git
    git.init(repo)
    ctx.ports.files.ensure_folder(repo)
    git.set_config(repo, "user.email", author)
    git.working(repo).index["tracked"] = b"x"
    git.working(repo).files.update({"tracked": b"y" if dirty else b"x", "untracked": b"x"})
    git.commit(repo, "first")
    ctx.ports.files.ensure_folder(ctx.LOG.parent)
    ctx.ports.proc.programs["ps"] = lambda call: (0, Result(0, b"micro-wormhole" if running else b"grep micro-wormhole"))
    gate(ctx, "ts", mode)
    details = "reason=target_unknown | dir=nowhere" if outcome == "passthrough" else f"repo={repo} | branch=main"
    if violations:
        details += " | violations=" + violations
    assert ctx.ports.files.read_text(ctx.LOG) == f"ts | gate-push | mode={mode} | result={outcome} | {details}\n"
    expected = ('{"permissionDecision": "deny", "reason": "git push to /home/fulcrum (branch main) blocked. '
                f'Violations: {violations}If push is intentional and the violations are expected, set '
                'CLAUDE_HOOK_MODE=warn for this session OR fix the violations and retry."}\n')
    assert ctx.stdout.getvalue() == (expected if outcome == "block" else "")
