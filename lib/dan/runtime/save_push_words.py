from __future__ import annotations

from typing import TYPE_CHECKING

from dan.wujiflow.save_push_switched import save_push_switched

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def save_push_words(git: GitRemotes, t) -> dict[str, str]:
    if not save_push_switched(git, str(t.repo), t.m):
        return {}
    return {
        "lead_verbs": (
            '`ccwuji status`, `ccwuji log`, `git diff`, `git log`, `ccwuji save "<sentence>"` on its own units, '
            '`ccwuji save-push "<sentence>"` before it hands back and for any unit commit worth keeping off the machine '
            "(a nonzero exit names its outcome and stops nothing; the lead names it in its hand-back; a question no "
            "document answers, the lead decides and carries on, and its save sentence ends with "
            '`Chose: <what and why>` on the same line: `ccwuji save-push "<sentence> Chose: <what and why>"`)'
        ),
        "vcs_rule_zone": (
            "Every ccwuji call, yours and your leads', runs `ccwuji` itself. In its own folder "
            'an agent runs `ccwuji save "<sentence>"`, `ccwuji absorb` and '
            "`ccwuji resolve`, and the reads `ccwuji status`, `ccwuji log`, `git diff` and `git log`. "
            'A lead runs `ccwuji save-push "<sentence>"` before it hands back, and for any unit commit worth keeping '
            "off the machine: it saves as `ccwuji save` does, then pushes the request branch to the team's checkpoint "
            "remote and checks it there; a bare `ccwuji save-push` saves nothing and pushes what is already saved; "
            "plain `ccwuji save` stays local. You run save-push only in a request folder, never in a zone folder, so "
            "it only ever pushes request branches. A nonzero exit names its outcome and stops nothing: "
            "the lead names the outcome in its hand-back, and tool-check's checkpoint pushes again. "
            "Every other ccwuji verb moves a branch, a folder "
            "or a record and is the landing script's (`ccwuji snapshot` is the end-of-turn hook's): you run no "
            "`ccwuji join`, `ccwuji need`, `ccwuji folder` or landing verb; the commands below do those steps. A question "
            "no document answers, you decide and carry on; your own save sentence then ends with "
            "`Chose: <what and why>` on the same line, since save takes one line: "
            '`ccwuji save "<sentence> Chose: <what and why>"` (a lead\'s Chose line is in its brief).'
        ),
    }
