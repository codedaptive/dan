from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def comment_only_squash(team: Team, commit: str) -> bool:
    """SPEC v5.5 §8 step 5 (S-18): the squash changes only comments, by the detector comment_only, with base the
    squash's parent: the origin it was made on or moved onto. Documents only (.md, the team's docs_only_suffixes)
    count as comment-only; a file in a language with no rule counts as code. An unreadable squash is not comment-only:
    it lands normally."""
    try:
        return host.comment_only(team.repo, f"{commit}^", tuple(team.c("docs_only_suffixes", [".md"])), commit)
    except (OSError, UnicodeDecodeError, ValueError):
        return False
