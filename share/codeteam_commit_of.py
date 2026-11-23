"""commit_of: the full commit ID a revision names, or "" when it names no single commit."""

import subprocess

import codeteam_jj


def commit_of(repo, revision, *, config=None, run=None) -> str:
    """Return the full commit ID revision names in repo, or "" when it names none, several, or a divergent change.

    With a team's jj config, a jj-style revision (a change ID or prefix, one starting with "@", or one ending in jj's
    parent "-") goes through codeteam_jj.resolve_revision, which under history "mr" reads mr's squash refs with git
    and starts no jj. A bare change-ID-shaped word the layer cannot resolve may still be a bookmark (such as `sky`),
    so it is tried once as a git ref. Everything else, and every call without a config, is one `git rev-parse`: it
    reads no jj config and never touches jj's operation log, which init relies on before the team's jj config exists."""
    if config is not None and _jj_style(revision):
        try:
            return codeteam_jj.resolve_revision(repo, revision, config=config, run=run)[1]
        except codeteam_jj.JjError:
            # Only a bare word may be a bookmark; "@" and "<rev>-" stay jj's, since git would read "@" as HEAD, which
            # the layer deliberately refuses under mr.
            if not codeteam_jj._CHANGE_ID.fullmatch(revision):
                return ""
    found = (run or subprocess.run)([codeteam_jj.GIT, "rev-parse", "--verify", "-q", f"{revision}^{{commit}}"],
                                    cwd=str(repo), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return found.stdout.strip() if found.returncode == 0 else ""


def _jj_style(revision) -> bool:
    # jj writes change IDs in k-z and git writes commit IDs in hex, so the two shapes never overlap.
    return revision.startswith("@") or revision.endswith("-") or bool(codeteam_jj._CHANGE_ID.fullmatch(revision))
